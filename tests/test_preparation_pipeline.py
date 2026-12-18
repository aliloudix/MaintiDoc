import uuid
import shutil

import pytest
import pymupdf

from sqlalchemy import delete

from backend.config import (
    RAW_DIR,
    PROCESSED_DIR,
    PREPARED_DIR,
    OCR_DIR,
    CHUNKS_DIR,
    IMAGES_DIR,
    TABLES_DIR,
    PAGES_DIR,
    S3_BUCKET
)

from backend.core.database import SessionLocal

from backend.core.storage_client import (
    get_storage_client
)

from backend.models.document import Document

from backend.repositories.document_repository import (
    DocumentRepository
)

from backend.repositories.chunk_repository import (
    ChunkRepository
)

from backend.ingestion.pipeline import IngestionPipeline

from backend.preprocessing.pipeline import (
    DataPreparationPipeline
)


@pytest.mark.e2e
def test_complete_preparation_pipeline(
    document_metadata
):

    unique_id = f"TEST-PREP-{uuid.uuid4().hex}"

    filename = f"{unique_id}.pdf"

    metadata = document_metadata.model_copy(

        update={

            "document_id": unique_id,

            "filename": filename
        }
    )

    pdf_path = RAW_DIR / filename

    uncertain = False

    # ==========================================
    # CREATION D'UN PDF SYNTHETIQUE
    # ==========================================

    with pymupdf.open() as pdf:

        page = pdf.new_page()

        page.insert_text(

            (72, 72),

            "MaintiDoc - Manuel de test",

            fontsize=16
        )

        page.insert_textbox(

            pymupdf.Rect(72, 120, 500, 350),

            "Ce document permet de tester la preparation "
            "des donnees documentaires. "
            "Le systeme SAN est un equipement de stockage. "
            "La plateforme MaintiDoc organise les connaissances "
            "et facilite la recherche documentaire.",

            fontsize=11
        )

        pdf.save(pdf_path)

    try:

        # ==========================================
        # 1. INGESTION
        # ==========================================

        ingestion = IngestionPipeline(
            render_dpi=72
        )

        ingestion_report = ingestion.ingest(
            metadata
        )

        uncertain = (
            ingestion_report.status == "commit_uncertain"
        )

        assert ingestion_report.status == "completed", (
            ingestion_report.errors
        )

        # ==========================================
        # 2. PREPARATION
        # ==========================================

        pipeline = DataPreparationPipeline()

        first_report = pipeline.prepare(
            metadata
        )

        uncertain = (
            first_report.status == "commit_uncertain"
        )

        assert first_report.status == "completed", (
            first_report.errors
        )

        assert first_report.total_chunks > 0

        assert first_report.text_chunks > 0

        assert first_report.persisted_chunks == (
            first_report.total_chunks
        )

        assert first_report.persistence_status == "created"

        # ==========================================
        # 3. IDEMPOTENCE
        # ==========================================

        second_report = pipeline.prepare(
            metadata
        )

        uncertain = (
            second_report.status == "commit_uncertain"
        )

        assert second_report.status == "completed", (
            second_report.errors
        )

        assert second_report.persistence_status == "skipped"

        assert second_report.total_chunks == (
            first_report.total_chunks
        )

        # ==========================================
        # 4. VERIFICATION POSTGRESQL
        # ==========================================

        with SessionLocal() as db:

            document_repository = DocumentRepository(db)

            chunk_repository = ChunkRepository(db)

            document = document_repository.get_document(

                unique_id,

                metadata.revision
            )

            assert document is not None

            chunks = chunk_repository.get_chunks(
                document
            )

            assert len(chunks) == first_report.total_chunks

            for chunk in chunks:

                assert chunk.content.strip()

                assert chunk.source_references

                assert set(chunk.access_groups) == set(
                    metadata.access_groups
                )

        # ==========================================
        # 5. VERIFICATION DES RAPPORTS
        # ==========================================

        report_path = (

            PREPARED_DIR

            / unique_id

            / metadata.revision

            / "preparation_report.json"
        )

        assert report_path.exists()

    finally:

        # Conserver les donnees si l'etat du commit
        # est incertain, pour permettre le diagnostic.

        if not uncertain:

            # Suppression du document de test uniquement.

            with SessionLocal() as db:

                db.execute(

                    delete(Document).where(

                        Document.document_id == unique_id
                    )
                )

                db.commit()

            # Suppression des objets RustFS du test.

            client = get_storage_client()

            prefix = f"documents/{unique_id}/"

            objects = list(

                client.list_objects(

                    S3_BUCKET,

                    prefix=prefix,

                    recursive=True
                )
            )

            for obj in objects:

                client.remove_object(

                    S3_BUCKET,

                    obj.object_name
                )

            # Suppression des fichiers locaux du test.

            pdf_path.unlink(missing_ok=True)

            for directory in (

                PROCESSED_DIR,

                PREPARED_DIR,

                OCR_DIR,

                CHUNKS_DIR,

                IMAGES_DIR,

                TABLES_DIR,

                PAGES_DIR
            ):

                test_directory = directory / unique_id

                if test_directory.exists():

                    shutil.rmtree(test_directory)