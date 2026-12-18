from pydantic import BaseModel, Field


class QualityReport(BaseModel):

    document_id: str

    revision: str

    total_pages: int

    total_elements: int = 0

    total_texts: int = 0

    total_tables: int = 0

    total_images: int = 0

    total_rendered_pages: int = 0

    errors: list[str] = Field(
        default_factory=list
    )

    warnings: list[str] = Field(
        default_factory=list
    )

    @property
    def is_valid(self) -> bool:

        return len(self.errors) == 0

    @property
    def status(self) -> str:

        if self.errors:
            return "failed"

        if self.warnings:
            return "passed_with_warnings"

        return "passed"

    def to_dict(self) -> dict:

        return {
            **self.model_dump(mode="json"),
            "is_valid": self.is_valid,
            "status": self.status
        }