from enum import Enum

from pydantic import BaseModel, Field


class OCRMode(str, Enum):

    NONE = "none"

    FULL_PAGE = "full_page"

    IMAGES_ONLY = "images_only"


class OCRDecision(BaseModel):

    page_number: int = Field(ge=1)

    requires_ocr: bool

    mode: OCRMode

    native_text_length: int = Field(ge=0)

    alphanumeric_ratio: float = Field(
        ge=0,
        le=1
    )

    image_count: int = Field(ge=0)

    image_coverage: float = Field(
        ge=0,
        le=1
    )

    image_regions: list[list[float]] = Field(
        default_factory=list
    )

    reason: str

class OCRWord(BaseModel):

    text: str

    confidence: float = Field(
        ge=0,
        le=100
    )

    bbox: list[float] = Field(
        min_length=4,
        max_length=4
    )

    block_number: int

    paragraph_number: int

    line_number: int


class OCRResult(BaseModel):

    document_id: str

    revision: str

    page_number: int = Field(ge=1)

    region_index: int = Field(ge=1)

    mode: OCRMode

    text: str = ""

    bbox: list[float] = Field(
        min_length=4,
        max_length=4
    )

    words: list[OCRWord] = Field(
        default_factory=list
    )

    average_confidence: float = Field(
        default=0,
        ge=0,
        le=100
    )

    total_words: int = Field(
        default=0,
        ge=0
    )

    rejected_words: int = Field(
        default=0,
        ge=0
    )

    language: str

    dpi: int

    extraction_method: str = "tesseract"

    execution_time_seconds: float = 0.0

    status: str = "pending"

    errors: list[str] = Field(
        default_factory=list
    )

class TextCleaningResult(BaseModel):

    original_text: str

    cleaned_text: str

    original_length: int = Field(ge=0)

    cleaned_length: int = Field(ge=0)

    original_word_count: int = Field(ge=0)

    cleaned_word_count: int = Field(ge=0)

    removed_characters: int = Field(
        default=0,
        ge=0
    )

    reduction_ratio: float = Field(
        default=0,
        ge=0,
        le=1
    )

    operations: list[str] = Field(
        default_factory=list
    )

    is_empty: bool = False

class LayoutType(str, Enum):

    HEADER = "header"

    FOOTER = "footer"

    HEADING = "heading"

    CAPTION = "caption"

    BODY = "body"


class LayoutBlock(BaseModel):

    source_id: str

    document_id: str

    revision: str

    page_number: int = Field(ge=1)

    text: str

    bbox: list[float] | None = None

    source_type: str

    access_groups: list[str] = Field(min_length=1)

    layout_type: LayoutType = LayoutType.BODY

    heading_level: int | None = None

    section_title: str | None = None

    repeated: bool = False

    include_in_chunking: bool = True

    classification_reason: str = ""

    metadata: dict = Field(default_factory=dict)

class CaptionMatch(BaseModel):

    caption_source_id: str

    caption_text: str

    figure_id: str | None = None

    score: float = Field(ge=0, le=1)

    vertical_distance: float = Field(ge=0)

    horizontal_overlap: float = Field(ge=0, le=1)

    position: str


class EnrichedImage(BaseModel):

    element_id: str

    document_id: str

    revision: str

    page_number: int = Field(ge=1)

    equipment_type: str

    equipment_id: str

    bbox: list[float] = Field(
        min_length=4,
        max_length=4
    )

    storage_key: str | None = None

    figure_id: str | None = None

    caption: str | None = None

    caption_source_id: str | None = None

    caption_score: float | None = Field(
        default=None,
        ge=0,
        le=1
    )

    ocr_text: str = ""

    ocr_source_ids: list[str] = Field(
        default_factory=list
    )

    ocr_average_confidence: float | None = None

    section_title: str | None = None

    section_source_id: str | None = None

    contextual_text: str = ""

    access_groups: list[str] = Field(min_length=1)

    matching_status: str = "unmatched"

    metadata: dict = Field(default_factory=dict)

class PreparedTableRow(BaseModel):

    row_index: int = Field(ge=1)

    values: list[str | None]

    structured_data: dict[str, str | None]

    semantic_text: str


class PreparedTable(BaseModel):

    element_id: str

    document_id: str

    revision: str

    page_number: int = Field(ge=1)

    equipment_type: str

    equipment_id: str

    bbox: list[float] | None = None

    storage_key: str | None = None

    headers: list[str]

    rows: list[PreparedTableRow]

    row_count: int = Field(ge=0)

    column_count: int = Field(ge=1)

    markdown: str

    semantic_text: str

    section_title: str | None = None

    section_source_id: str | None = None

    access_groups: list[str] = Field(min_length=1)

    warnings: list[str] = Field(default_factory=list)

    metadata: dict = Field(default_factory=dict)

class ChunkType(str, Enum):

    TEXT = "text"

    TABLE = "table"

    IMAGE = "image"


class PreparedChunk(BaseModel):

    chunk_id: str

    document_id: str

    revision: str

    chunk_type: ChunkType

    chunk_index: int = Field(ge=1)

    content: str = Field(min_length=1)

    token_count: int = Field(ge=1)

    source_ids: list[str] = Field(min_length=1)

    page_numbers: list[int] = Field(min_length=1)

    section_title: str | None = None

    equipment_type: str

    equipment_id: str

    access_groups: list[str] = Field(min_length=1)

    storage_keys: list[str] = Field(
        default_factory=list
    )

    metadata: dict = Field(
        default_factory=dict
    )

class SourceReference(BaseModel):

    source_id: str

    source_type: str

    page_number: int = Field(ge=1)

    bbox: list[float] | None = None

    storage_key: str | None = None


class EnrichedChunk(PreparedChunk):

    document_title: str

    document_type: str

    language: str

    source: str

    source_sha256: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )

    original_storage_key: str

    source_references: list[SourceReference] = Field(
        min_length=1
    )

    reference_pages: list[int] = Field(
        min_length=1
    )

    def to_qdrant_payload(self) -> dict:

        return self.model_dump(mode="json")

class PreparationReport(BaseModel):

    document_id: str

    revision: str

    source_sha256: str | None = None

    status: str = "pending"

    current_stage: str = "initialization"

    total_pages: int = 0

    pages_requiring_ocr: int = 0

    total_ocr_regions: int = 0

    completed_ocr_regions: int = 0

    failed_ocr_regions: int = 0

    total_native_texts: int = 0

    total_ocr_texts: int = 0

    total_layout_blocks: int = 0

    excluded_layout_blocks: int = 0

    total_images: int = 0

    matched_images: int = 0

    total_tables: int = 0

    total_table_rows: int = 0

    total_chunks: int = 0

    text_chunks: int = 0

    table_chunks: int = 0

    image_chunks: int = 0

    total_tokens: int = 0

    min_tokens: int = 0

    max_tokens: int = 0

    average_tokens: float = 0.0

    persisted_chunks: int = 0

    persistence_status: str | None = None

    execution_time_seconds: float = 0.0

    stage_durations: dict[str, float] = Field(
        default_factory=dict
    )

    warnings: list[str] = Field(
        default_factory=list
    )

    errors: list[str] = Field(
        default_factory=list
    )