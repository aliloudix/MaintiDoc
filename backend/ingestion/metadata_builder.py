from typing import Any

from backend.schemas.ingestion import (
    DocumentMetadata,
    ExtractedElement,
    ElementType
)


class MetadataBuilder:

    def __init__(
        self,
        document_metadata: DocumentMetadata
    ):

        self.document_metadata = document_metadata

    def build_element_id(
        self,
        page_number: int,
        element_type: ElementType,
        element_index: int
    ) -> str:

        return (
            f"{self.document_metadata.document_id}:"
            f"{self.document_metadata.revision}:"
            f"P{page_number:03d}:"
            f"{element_type.value.upper()}:"
            f"{element_index:03d}"
        )

    def build(
        self,
        element_type: ElementType,
        page_number: int,
        element_index: int,
        content: str | None = None,
        local_path: str | None = None,
        storage_key: str | None = None,
        bbox: list[float] | None = None,
        metadata: dict[str, Any] | None = None
    ) -> ExtractedElement:

        element_id = self.build_element_id(
            page_number=page_number,
            element_type=element_type,
            element_index=element_index
        )

        return ExtractedElement(

            element_id=element_id,

            document_id=self.document_metadata.document_id,

            revision=self.document_metadata.revision,

            element_type=element_type,

            page_number=page_number,

            element_index=element_index,

            content=content,

            local_path=local_path,

            storage_key=storage_key,

            bbox=bbox,

            equipment_type=self.document_metadata.equipment_type,

            equipment_id=self.document_metadata.equipment_id,

            access_groups=list(
                self.document_metadata.access_groups
            ),

            metadata={
                **(metadata or {}),

                "document_title":
                    self.document_metadata.title,

                "language":
                    self.document_metadata.language,

                "source":
                    self.document_metadata.source,

                "document_type":
                    self.document_metadata.document_type
            }
        )