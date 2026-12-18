from enum import Enum

from typing import Any

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    field_validator
)


class ElementType(str, Enum):

    TEXT = "text"
    TABLE = "table"
    IMAGE = "image"
    PAGE = "page"


class DocumentMetadata(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    document_id: str = Field(
        min_length=1,
        max_length=100
    )

    filename: str = Field(
        min_length=1,
        max_length=500
    )

    title: str = Field(
        min_length=1,
        max_length=500
    )

    revision: str = Field(
        min_length=1,
        max_length=50
    )

    language: str = "fr"

    equipment_type: str = Field(
        min_length=1,
        max_length=100
    )

    equipment_id: str = Field(
        min_length=1,
        max_length=100
    )

    document_type: str = Field(
        min_length=1,
        max_length=100
    )

    source: str = "pedagogical"

    access_groups: list[str] = Field(
        min_length=1
    )

    status: str = "active"

    @field_validator("access_groups")
    @classmethod
    def validate_groups(cls, groups):

        normalized = sorted({
            group.strip()
            for group in groups
            if group.strip()
        })

        if not normalized:
            raise ValueError(
                "Au moins un groupe d'acces est requis."
            )

        return normalized


class ExtractedElement(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    element_id: str = Field(
        min_length=1,
        max_length=255
    )

    document_id: str

    revision: str

    element_type: ElementType

    page_number: int = Field(ge=1)

    element_index: int = Field(ge=1)

    content: str | None = None

    local_path: str | None = None

    storage_key: str | None = None

    bbox: list[float] | None = None

    equipment_type: str

    equipment_id: str

    access_groups: list[str] = Field(
        min_length=1
    )

    metadata: dict[str, Any] = Field(
        default_factory=dict
    )

    @field_validator("bbox")
    @classmethod
    def validate_bbox(cls, value):

        if value is None:
            return value

        if len(value) != 4:
            raise ValueError(
                "La bbox doit contenir 4 coordonnees."
            )

        x0, y0, x1, y1 = value

        if x1 < x0 or y1 < y0:
            raise ValueError(
                "Coordonnees bbox invalides."
            )

        return value


class IngestionResult(BaseModel):

    document_id: str

    revision: str

    total_pages: int = Field(ge=1)

    total_texts: int = Field(default=0, ge=0)

    total_tables: int = Field(default=0, ge=0)

    total_images: int = Field(default=0, ge=0)

    total_rendered_pages: int = Field(default=0, ge=0)

    elements: list[ExtractedElement] = Field(
        default_factory=list
    )

    errors: list[str] = Field(
        default_factory=list
    )

    status: str = "pending"

    @property
    def total_elements(self):

        return len(self.elements)