import uuid

import pytest

from backend.core.database import SessionLocal

from backend.repositories.document_repository import (
    DocumentRepository
)

from backend.repositories.chunk_repository import (
    ChunkRepository
)


@pytest.fixture
def repository_context(
    document_metadata,
    enriched_chunk
):

    db = SessionLocal()

    try:

        document_repository = DocumentRepository(db)

        chunk_repository = ChunkRepository(db)

        unique_id = f"TEST-{uuid.uuid4().hex}"

        metadata = document_metadata.model_copy(

            update={
                "document_id": unique_id
            }
        )

        document = document_repository.create_document(

            metadata=metadata,

            sha256="a" * 64,

            storage_key="tests/document.pdf",

            total_pages=5
        )

        document_repository.update_status(

            document,

            "completed"
        )

        chunk = enriched_chunk.model_copy(

            update={

                "chunk_id": f"CHK-{uuid.uuid4().hex}",

                "document_id": unique_id
            }
        )

        yield db, chunk_repository, document, chunk

    finally:

        db.rollback()

        db.close()


@pytest.mark.integration
def test_save_chunks(repository_context):

    db, repository, document, chunk = repository_context

    result = repository.save_chunks(

        document,

        [chunk]
    )

    assert result["status"] == "created"

    assert repository.count_chunks(document) == 1


@pytest.mark.integration
def test_idempotence(repository_context):

    db, repository, document, chunk = repository_context

    repository.save_chunks(
        document,
        [chunk]
    )

    result = repository.save_chunks(
        document,
        [chunk]
    )

    assert result["status"] == "skipped"

    assert repository.count_chunks(document) == 1


@pytest.mark.integration
def test_get_chunk(repository_context):

    db, repository, document, chunk = repository_context

    repository.save_chunks(
        document,
        [chunk]
    )

    saved_chunk = repository.get_chunk_by_id(
        chunk.chunk_id
    )

    assert saved_chunk is not None

    assert saved_chunk.content == chunk.content


@pytest.mark.integration
def test_update_chunks(repository_context):

    db, repository, document, chunk = repository_context

    repository.save_chunks(
        document,
        [chunk]
    )

    updated_chunk = chunk.model_copy(

        update={

            "content": "Nouveau contenu de test."
        }
    )

    result = repository.save_chunks(

        document,

        [updated_chunk]
    )

    assert result["status"] == "updated"

    assert repository.count_chunks(document) == 1


@pytest.mark.integration
def test_reject_invalid_access_groups(
    repository_context
):

    db, repository, document, chunk = repository_context

    invalid_chunk = chunk.model_copy(

        update={
            "access_groups": ["unauthorized"]
        }
    )

    with pytest.raises(ValueError):

        repository.save_chunks(

            document,

            [invalid_chunk]
        )

    assert repository.count_chunks(document) == 0


@pytest.mark.integration
def test_statistics(repository_context):

    db, repository, document, chunk = repository_context

    repository.save_chunks(
        document,
        [chunk]
    )

    statistics = repository.get_statistics(
        document
    )

    assert statistics["total_chunks"] == 1

    assert statistics["statistics"]["text"] == 1

    assert statistics["total_tokens"] == chunk.token_count