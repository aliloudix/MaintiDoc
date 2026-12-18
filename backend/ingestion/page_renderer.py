import hashlib

import pymupdf

from backend.config import PAGES_DIR

from backend.schemas.ingestion import (
    DocumentMetadata,
    ExtractedElement,
    ElementType
)

from backend.ingestion.metadata_builder import (
    MetadataBuilder
)


class PageRenderer:

    def __init__(
        self,
        document_metadata: DocumentMetadata,
        dpi: int = 200
    ):

        if not 72 <= dpi <= 300:

            raise ValueError(
                "La resolution doit etre comprise "
                "entre 72 et 300 DPI."
            )

        self.document_metadata = document_metadata

        self.dpi = dpi

        self.metadata_builder = MetadataBuilder(
            document_metadata
        )

        self.output_directory = (
            PAGES_DIR /
            document_metadata.document_id /
            document_metadata.revision
        )

        self.output_directory.mkdir(
            parents=True,
            exist_ok=True
        )

    def render_page(
        self,
        page: pymupdf.Page
    ) -> ExtractedElement:

        page_number = page.number + 1

        filename = (
            f"page_{page_number:03d}.png"
        )

        output_path = (
            self.output_directory / filename
        )

        pixmap = page.get_pixmap(

            dpi=self.dpi,

            colorspace=pymupdf.csRGB,

            alpha=False
        )

        pixmap.save(output_path)

        image_hash = hashlib.sha256(
            output_path.read_bytes()
        ).hexdigest()

        # Les coordonnees restent dans le repere PDF
        # non pivote, comme pour les blocs extraits.
        page_rect = page.rect * page.derotation_matrix

        element = self.metadata_builder.build(

            element_type=ElementType.PAGE,

            page_number=page_number,

            element_index=1,

            content=None,

            local_path=str(output_path),

            bbox=[
                float(page_rect.x0),
                float(page_rect.y0),
                float(page_rect.x1),
                float(page_rect.y1)
            ],

            metadata={

                "extraction_method":
                    "pymupdf_page_render",

                "dpi":
                    self.dpi,

                "width":
                    pixmap.width,

                "height":
                    pixmap.height,

                "format":
                    "png",

                "rotation":
                    page.rotation,

                "sha256":
                    image_hash,

                "file_size_bytes":
                    output_path.stat().st_size
            }
        )

        return element

    def render_document(
        self,
        document: pymupdf.Document
    ) -> list[ExtractedElement]:

        elements = []

        for page in document:

            element = self.render_page(page)

            elements.append(element)

            print(
                f"Page {page.number + 1:02d} : "
                f"{element.metadata['width']} x "
                f"{element.metadata['height']} px"
            )

        return elements