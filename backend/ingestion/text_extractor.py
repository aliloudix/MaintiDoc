import re

import pymupdf

from backend.schemas.ingestion import (
    DocumentMetadata,
    ExtractedElement,
    ElementType
)

from backend.ingestion.metadata_builder import (
    MetadataBuilder
)


class TextExtractor:

    def __init__(
        self,
        document_metadata: DocumentMetadata
    ):

        self.metadata_builder = MetadataBuilder(
            document_metadata
        )

    @staticmethod
    def clean_text(text: str) -> str:

        # Normaliser les retours a la ligne
        text = text.replace("\r\n", "\n")
        text = text.replace("\r", "\n")

        # Supprimer les caracteres de controle
        text = re.sub(
            r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]",
            "",
            text
        )

        # Normaliser les espaces
        text = re.sub(r"[ \t]+", " ", text)

        # Supprimer les lignes vides excessives
        text = re.sub(r"\n{3,}", "\n\n", text)

        return text.strip()

    def extract_page(
        self,
        page: pymupdf.Page
    ) -> list[ExtractedElement]:

        elements = []

        page_number = page.number + 1

        blocks = page.get_text(
            "blocks",
            sort=True
        )

        element_index = 0

        for block in blocks:

            (
                x0,
                y0,
                x1,
                y1,
                raw_text,
                block_number,
                block_type
            ) = block

            # Type 0 : bloc textuel
            if block_type != 0:
                continue

            content = self.clean_text(raw_text)

            if not content:
                continue

            element_index += 1

            element = self.metadata_builder.build(

                element_type=ElementType.TEXT,

                page_number=page_number,

                element_index=element_index,

                content=content,

                bbox=[
                    float(x0),
                    float(y0),
                    float(x1),
                    float(y1)
                ],

                metadata={
                    "extraction_method":
                        "pymupdf_blocks",

                    "block_number":
                        block_number,

                    "character_count":
                        len(content),

                    "word_count":
                        len(content.split())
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
                f"{len(page_elements)} blocs textuels"
            )

        return all_elements
    