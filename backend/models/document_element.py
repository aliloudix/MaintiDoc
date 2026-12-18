import uuid
from datetime import datetime

from sqlalchemy import (
    String,
    Integer,
    Text,
    DateTime,
    ForeignKey,
    CheckConstraint,
    UniqueConstraint,
    func
)

from sqlalchemy.dialects.postgresql import UUID, JSONB

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship
)

from backend.core.database import Base


class DocumentElement(Base):

    __tablename__ = "document_elements"

    __table_args__ = (

        CheckConstraint(
            "element_type IN ('text', 'table', 'image', 'page')",
            name="ck_element_type"
        ),

        CheckConstraint(
            "page_number >= 1",
            name="ck_page_number"
        ),

        CheckConstraint(
            "element_index >= 1",
            name="ck_element_index"
        ),

        UniqueConstraint(
            "document_fk",
            "page_number",
            "element_type",
            "element_index",
            name="uq_document_element_position"
        ),

    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    document_fk: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "documents.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    element_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True
    )

    element_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        index=True
    )

    page_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    element_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    content: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    storage_key: Mapped[str | None] = mapped_column(
        String(1000),
        nullable=True
    )

    bbox: Mapped[list[float] | None] = mapped_column(
        JSONB,
        nullable=True
    )

    element_metadata: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict
    )

    access_groups: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    document: Mapped["Document"] = relationship(
        "Document",
        back_populates="elements"
    )