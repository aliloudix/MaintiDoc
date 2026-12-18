import shutil
import uuid

import pytest

from sqlalchemy import delete

from backend.config import (
    RAW_DIR,
    PROCESSED_DIR,
    IMAGES_DIR,
    TABLES_DIR,
    PAGES_DIR,
    S3_BUCKET
)

from backend.models import Document

from backend.core.database import SessionLocal

from backend.core.storage_client import (
    get_storage_client
)

from backend.ingestion.pipeline import (
    IngestionPipeline
)

from backend.repositories.document_repository import (
    DocumentRepository
)


pytestmark = [
    pytest.mark.integration,
    pytest.mark.e2e
]


def test_complete_pipeline(
    document_metadata,
    sample_pdf
):

    unique_id = uuid.uuid4().hex

    document_metadata.document_id = (
        f"TEST-{unique_id}"
    )

    document_metadata.filename = (
        f"test_{unique_id}.pdf"
    )

    destination = (
        RAW_DIR / document_metadata.filename
    )

    prefix = (
        f"documents/"
        f"{document_metadata.document_id}/"
        f"{document_metadata.revision}/"
    )

    safe_to_cleanup = True

    shutil.copy2(
        sample_pdf,
        destination
    )

    try:

        pipeline = IngestionPipeline(
            render_dpi=72
        )

        first_report = pipeline.ingest(
            document_metadata
        )

        if first_report.status == "commit_uncertain":

            safe_to_cleanup = False

        assert first_report.status == "completed", (
            first_report.errors
        )

        assert first_report.total_pages == 1

        assert first_report.total_texts > 0

        assert first_report.total_rendered_pages == 1

        assert first_report.database_id is not None

        # Verification de l'idempotence

        second_report = pipeline.ingest(
            document_metadata
        )

        if second_report.status == "commit_uncertain":

            safe_to_cleanup = False

        assert second_report.status == "skipped"

        assert (
            first_report.database_id
            == second_report.database_id
        )

        # Verification PostgreSQL

        with SessionLocal() as db:

            repository = DocumentRepository(db)

            document = repository.get_document(
                document_metadata.document_id,
                document_metadata.revision
            )

            assert document is not None

            assert document.status == "completed"

            assert repository.count_elements(
                document
            ) == first_report.total_elements

        # Verification RustFS

        client = get_storage_client()

        objects = list(
            client.list_objects(
                S3_BUCKET,
                prefix=prefix,
                recursive=True
            )
        )

        assert len(objects) == (
            first_report.total_uploaded_objects
        )

    finally:

        if safe_to_cleanup:

            # Supprimer uniquement le document de test

            with SessionLocal.begin() as db:

                db.execute(
                    delete(Document).where(
                        Document.document_id
                        == document_metadata.document_id,

                        Document.revision
                        == document_metadata.revision
                    )
                )

            # Nettoyer les objets du test

            client = get_storage_client()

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

            # Nettoyer les fichiers locaux du test

            destination.unlink(missing_ok=True)

            for directory in [
                PROCESSED_DIR,
                IMAGES_DIR,
                TABLES_DIR,
                PAGES_DIR
            ]:

                test_directory = (
                    directory /
                    document_metadata.document_id
                )

                if test_directory.exists():

                    shutil.rmtree(test_directory)