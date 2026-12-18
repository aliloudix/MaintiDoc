import uuid

from sqlalchemy import (
    String,
    Integer,
    Text,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
    func
)

from sqlalchemy.dialects.postgresql import (
    UUID,
    JSONB
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship
)

from backend.core.database import Base


class Chunk(Base):

    __tablename__ = "chunks"

    __table_args__ = (

        UniqueConstraint(
            "document_fk",
            "chunk_index",
            name="uq_document_chunk_index"
        ),

        CheckConstraint(
            "chunk_type IN ('text', 'table', 'image')",
            name="ck_chunk_type"
        ),

        CheckConstraint(
            "token_count > 0",
            name="ck_chunk_token_count"
        ),

        CheckConstraint(
            "chunk_index > 0",
            name="ck_chunk_index"
        ),
    )

    # ==========================================
    # IDENTIFIANTS
    # ==========================================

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

    chunk_id: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False
    )

    chunk_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    chunk_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        index=True
    )

    # ==========================================
    # CONTENU
    # ==========================================

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    token_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    section_title: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    # ==========================================
    # REFERENCES DOCUMENTAIRES
    # ==========================================

    source_ids: Mapped[list] = mapped_column(
        JSONB,
        nullable=False
    )

    page_numbers: Mapped[list] = mapped_column(
        JSONB,
        nullable=False
    )

    reference_pages: Mapped[list] = mapped_column(
        JSONB,
        nullable=False
    )

    source_references: Mapped[list] = mapped_column(
        JSONB,
        nullable=False
    )

    storage_keys: Mapped[list] = mapped_column(
        JSONB,
        nullable=False,
        default=list
    )

    # ==========================================
    # SECURITE ET INTEGRITE
    # ==========================================

    access_groups: Mapped[list] = mapped_column(
        JSONB,
        nullable=False
    )

    source_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False
    )

    # ==========================================
    # METADONNEES COMPLETES
    # ==========================================

    chunk_metadata: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict
    )

    # ==========================================
    # AUDIT
    # ==========================================

    created_at = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # ==========================================
    # RELATION
    # ==========================================

    document = relationship(
        "Document",
        back_populates="chunks"
    )