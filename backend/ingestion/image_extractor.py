import hashlib
import re

from io import BytesIO

import pymupdf

from PIL import Image

from backend.config import IMAGES_DIR

from backend.schemas.ingestion import (
    DocumentMetadata,
    ExtractedElement,
    ElementType
)

from backend.ingestion.metadata_builder import (
    MetadataBuilder
)


class ImageExtractor:

    def __init__(
        self,
        document_metadata: DocumentMetadata
    ):

        self.document_metadata = document_metadata

        self.metadata_builder = MetadataBuilder(
            document_metadata
        )

        self.output_directory = (
            IMAGES_DIR /
            document_metadata.document_id /
            document_metadata.revision
        )

        self.output_directory.mkdir(
            parents=True,
            exist_ok=True
        )

    @staticmethod
    def calculate_sha256(data: bytes) -> str:

        return hashlib.sha256(data).hexdigest()

    @staticmethod
    def extract_figure_references(
        page: pymupdf.Page
    ) -> list[str]:

        text = page.get_text("text")

        references = re.findall(
            r"\bFIG-\d+\b",
            text,
            flags=re.IGNORECASE
        )

        return sorted({
            reference.upper()
            for reference in references
        })

    def extract_page(
        self,
        page: pymupdf.Page
    ) -> list[ExtractedElement]:

        elements = []

        page_number = page.number + 1

        page_references = (
            self.extract_figure_references(page)
        )

        page_data = page.get_text("dict")

        image_blocks = [
            block
            for block in page_data["blocks"]
            if block["type"] == 1
        ]

        element_index = 0

        for block in image_blocks:

            image_bytes = block.get("image")

            if not image_bytes:
                continue

            element_index += 1

            original_hash = (
                self.calculate_sha256(image_bytes)
            )

            filename = (
                f"page_{page_number:03d}_"
                f"image_{element_index:03d}.png"
            )

            output_path = (
                self.output_directory / filename
            )

            with Image.open(
                BytesIO(image_bytes)
            ) as image:

                width, height = image.size

                image.convert("RGB").save(
                    output_path,
                    format="PNG"
                )

            saved_hash = self.calculate_sha256(
                output_path.read_bytes()
            )

            bbox = [
                float(value)
                for value in block["bbox"]
            ]

            element = self.metadata_builder.build(

                element_type=ElementType.IMAGE,

                page_number=page_number,

                element_index=element_index,

                content=None,

                local_path=str(output_path),

                bbox=bbox,

                metadata={

                    "extraction_method":
                        "pymupdf_image_blocks",

                    "width":
                        width,

                    "height":
                        height,

                    "original_format":
                        block.get("ext"),

                    "saved_format":
                        "png",

                    "original_sha256":
                        original_hash,

                    "saved_sha256":
                        saved_hash,

                    "file_size_bytes":
                        output_path.stat().st_size,

                    "page_figure_references":
                        page_references,

                    "figure_id":
                        None,

                    "caption":
                        None
                }
            )

            elements.append(element)

        return elements

    def extract_document(
        self,
        document: pymupdf.Document
    ) -> list[ExtractedElement]:

        all_elements = []

        for page in document:

            page_elements = self.extract_page(page)

            all_elements.extend(page_elements)

            print(
                f"Page {page.number + 1:02d} : "
                f"{len(page_elements)} images"
            )

        return all_elements