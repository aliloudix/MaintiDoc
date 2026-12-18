from pydantic import BaseModel, Field


class PipelineReport(BaseModel):

    document_id: str

    revision: str

    status: str = "pending"

    sha256: str | None = None

    run_id: str | None = None

    database_id: str | None = None

    original_storage_key: str | None = None

    quality_report_key: str | None = None

    elements_report_key: str | None = None

    total_pages: int = 0

    total_texts: int = 0

    total_tables: int = 0

    total_images: int = 0

    total_rendered_pages: int = 0

    total_elements: int = 0

    total_uploaded_objects: int = 0

    execution_time_seconds: float = 0.0

    errors: list[str] = Field(
        default_factory=list
    )

    warnings: list[str] = Field(
        default_factory=list
    )