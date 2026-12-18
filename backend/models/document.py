import uuid
from datetime import datetime

from sqlalchemy import (
    String,
    Integer,
    DateTime,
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


class Document(Base):

    __tablename__ = "documents"

    __table_args__ = (
        UniqueConstraint(
            "document_id",
            "revision",
            name="uq_document_revision"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    document_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True
    )

    title: Mapped[str] = mapped_column(
        String(500),
        nullable=False
    )

    filename: Mapped[str] = mapped_column(
        String(500),
        nullable=False
    )

    revision: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    language: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="fr"
    )

    equipment_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    equipment_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    document_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    access_groups: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list
    )

    sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True
    )

    storage_key: Mapped[str] = mapped_column(
        String(1000),
        nullable=False
    )

    total_pages: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="pending"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    elements: Mapped[list["DocumentElement"]] = relationship(
        "DocumentElement",
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True
    )

    chunks = relationship(
        "Chunk",
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True
    )