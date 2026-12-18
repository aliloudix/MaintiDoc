from collections import Counter

from sqlalchemy import (
    select,
    delete,
    func
)

from sqlalchemy.orm import Session

from backend.models.document import Document

from backend.models.chunk import Chunk

from backend.schemas.preprocessing import EnrichedChunk

from backend.config import CHUNK_SIZE


class ChunkRepository:

    def __init__(self, db: Session):

        self.db = db

    # ==========================================
    # RECUPERATION DES CHUNKS
    # ==========================================

    def get_chunks(
        self,
        document: Document
    ) -> list[Chunk]:

        statement = (

            select(Chunk)

            .where(
                Chunk.document_fk == document.id
            )

            .order_by(
                Chunk.chunk_index
            )
        )

        return list(
            self.db.scalars(statement).all()
        )

    def get_chunk_by_id(
        self,
        chunk_id: str
    ) -> Chunk | None:

        statement = select(Chunk).where(
            Chunk.chunk_id == chunk_id
        )

        return self.db.scalar(statement)

    # ==========================================
    # COMPTAGE
    # ==========================================

    def count_chunks(
        self,
        document: Document
    ) -> int:

        statement = (

            select(func.count(Chunk.id))

            .where(
                Chunk.document_fk == document.id
            )
        )

        return self.db.scalar(statement) or 0

    # ==========================================
    # VALIDATION
    # ==========================================

    def validate_chunk(
        self,
        document: Document,
        chunk: EnrichedChunk
    ):

        if chunk.document_id != document.document_id:

            raise ValueError("Document ID invalide.")

        if chunk.revision != document.revision:

            raise ValueError("Revision invalide.")

        if chunk.source_sha256 != document.sha256:

            raise ValueError("SHA256 invalide.")

        if chunk.original_storage_key != document.storage_key:

            raise ValueError("Original storage key invalide.")

        if chunk.equipment_id != document.equipment_id:

            raise ValueError("Equipment ID invalide.")

        if chunk.equipment_type != document.equipment_type:

            raise ValueError("Equipment type invalide.")

        if set(chunk.access_groups) != set(
            document.access_groups
        ):

            raise ValueError("Access groups invalides.")

        if not chunk.content.strip():

            raise ValueError("Chunk vide.")

        if not 1 <= chunk.token_count <= CHUNK_SIZE:

            raise ValueError("Token count invalide.")

        for page in (
            chunk.page_numbers
            + chunk.reference_pages
        ):

            if not 1 <= page <= document.total_pages:

                raise ValueError(
                    f"Page invalide : {page}"
                )

        reference_ids = {
            ref.source_id
            for ref in chunk.source_references
        }

        if reference_ids != set(chunk.source_ids):

            raise ValueError(
                "References documentaires incoherentes."
            )

        reference_pages = {
            ref.page_number
            for ref in chunk.source_references
        }

        if reference_pages != set(chunk.reference_pages):

            raise ValueError(
                "Pages des references incoherentes."
            )

    def validate_chunks(
        self,
        document: Document,
        chunks: list[EnrichedChunk]
    ):

        if document.status != "completed":

            raise ValueError(
                "Ingestion documentaire non finalisee."
            )

        if not chunks:

            raise ValueError(
                "Aucun chunk a enregistrer."
            )

        chunk_ids = set()

        chunk_indexes = set()

        for chunk in chunks:

            self.validate_chunk(
                document,
                chunk
            )

            if chunk.chunk_id in chunk_ids:

                raise ValueError(
                    f"Chunk ID duplique : {chunk.chunk_id}"
                )

            if chunk.chunk_index in chunk_indexes:

                raise ValueError(
                    f"Chunk index duplique : {chunk.chunk_index}"
                )

            chunk_ids.add(chunk.chunk_id)

            chunk_indexes.add(chunk.chunk_index)

    # ==========================================
    # CONVERSION PYDANTIC VERS SQLALCHEMY
    # ==========================================

    def build_chunk(
        self,
        document: Document,
        chunk: EnrichedChunk
    ) -> Chunk:

        return Chunk(

            document_fk=document.id,

            chunk_id=chunk.chunk_id,

            chunk_index=chunk.chunk_index,

            chunk_type=chunk.chunk_type.value,

            content=chunk.content,

            token_count=chunk.token_count,

            section_title=chunk.section_title,

            source_ids=chunk.source_ids,

            page_numbers=chunk.page_numbers,

            reference_pages=chunk.reference_pages,

            source_references=[

                reference.model_dump(mode="json")

                for reference in chunk.source_references
            ],

            storage_keys=chunk.storage_keys,

            access_groups=chunk.access_groups,

            source_sha256=chunk.source_sha256,

            chunk_metadata=chunk.model_dump(
                mode="json"
            )
        )

    # ==========================================
    # SUPPRESSION DES CHUNKS
    # ==========================================

    def delete_chunks(
        self,
        document: Document
    ):

        statement = delete(Chunk).where(
            Chunk.document_fk == document.id
        )

        self.db.execute(statement)

        self.db.flush()

    # ==========================================
    # PERSISTANCE IDEMPOTENTE
    # ==========================================

    def save_chunks(
        self,
        document: Document,
        chunks: list[EnrichedChunk]
    ) -> dict:

        # Verrouillage du document pour eviter
        # deux remplacements simultanes.

        locked_document = self.db.scalar(

            select(Document)

            .where(Document.id == document.id)

            .with_for_update()

            .execution_options(
                populate_existing=True
            )
        )

        if locked_document is None:

            raise ValueError("Document introuvable.")

        self.validate_chunks(
            locked_document,
            chunks
        )

        existing_chunks = self.get_chunks(
            locked_document
        )

        existing_payloads = {

            chunk.chunk_id: chunk.chunk_metadata

            for chunk in existing_chunks
        }

        incoming_payloads = {

            chunk.chunk_id: chunk.model_dump(
                mode="json"
            )

            for chunk in chunks
        }

        # Aucun changement : aucune reinsertion.

        if existing_payloads == incoming_payloads:

            return {

                "status": "skipped",

                "previous_chunks": len(existing_chunks),

                "saved_chunks": len(existing_chunks)
            }

        previous_count = len(existing_chunks)

        # Remplacement transactionnel.

        if existing_chunks:

            self.delete_chunks(
                locked_document
            )

        database_chunks = [

            self.build_chunk(
                locked_document,
                chunk
            )

            for chunk in chunks
        ]

        self.db.add_all(database_chunks)

        self.db.flush()

        saved_count = self.count_chunks(
            locked_document
        )

        if saved_count != len(chunks):

            raise RuntimeError(
                "Nombre de chunks enregistres incoherent."
            )

        return {

            "status": (
                "updated"
                if previous_count
                else "created"
            ),

            "previous_chunks": previous_count,

            "saved_chunks": saved_count
        }

    # ==========================================
    # STATISTIQUES
    # ==========================================

    def get_statistics(
        self,
        document: Document
    ) -> dict:

        chunks = self.get_chunks(document)

        statistics = Counter(

            chunk.chunk_type

            for chunk in chunks
        )

        token_counts = [

            chunk.token_count

            for chunk in chunks
        ]

        return {

            "total_chunks": len(chunks),

            "statistics": dict(statistics),

            "total_tokens": sum(token_counts),

            "min_tokens": min(
                token_counts,
                default=0
            ),

            "max_tokens": max(
                token_counts,
                default=0
            ),

            "average_tokens": (

                round(
                    sum(token_counts) / len(token_counts),
                    2
                )

                if token_counts else 0
            )
        }