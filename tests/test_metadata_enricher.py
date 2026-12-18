import pytest

from backend.preprocessing.metadata_enricher import (
    MetadataEnricher
)


@pytest.fixture
def enricher(
    document_metadata,
    source_reference
):

    instance = MetadataEnricher(

        document_metadata=document_metadata,

        source_sha256="a" * 64,

        original_storage_key="tests/document.pdf",

        total_pages=5
    )

    instance.register_reference(
        source_reference
    )

    return instance


@pytest.mark.unit
def test_enrich_chunk(
    enricher,
    prepared_chunk,
    document_metadata
):

    result = enricher.enrich_chunk(
        prepared_chunk
    )

    assert result.document_title == document_metadata.title

    assert result.source_sha256 == "a" * 64

    assert result.reference_pages == [1]

    assert len(result.source_references) == 1


@pytest.mark.unit
def test_preserve_chunk_id(
    enricher,
    prepared_chunk
):

    result = enricher.enrich_chunk(
        prepared_chunk
    )

    assert result.chunk_id == prepared_chunk.chunk_id


@pytest.mark.unit
def test_unknown_source(
    enricher,
    prepared_chunk
):

    invalid_chunk = prepared_chunk.model_copy(

        update={
            "source_ids": ["UNKNOWN"]
        }
    )

    with pytest.raises(
        ValueError,
        match="Source introuvable"
    ):

        enricher.enrich_chunk(
            invalid_chunk
        )


@pytest.mark.unit
def test_invalid_document(
    enricher,
    prepared_chunk
):

    invalid_chunk = prepared_chunk.model_copy(

        update={
            "document_id": "OTHER-DOCUMENT"
        }
    )

    with pytest.raises(ValueError):

        enricher.enrich_chunk(
            invalid_chunk
        )


@pytest.mark.unit
def test_invalid_access_groups(
    enricher,
    prepared_chunk
):

    invalid_chunk = prepared_chunk.model_copy(

        update={
            "access_groups": ["unauthorized"]
        }
    )

    with pytest.raises(ValueError):

        enricher.enrich_chunk(
            invalid_chunk
        )


@pytest.mark.unit
def test_invalid_revision(
    enricher,
    prepared_chunk
):

    invalid_chunk = prepared_chunk.model_copy(

        update={
            "revision": "99.0"
        }
    )

    with pytest.raises(ValueError):

        enricher.enrich_chunk(
            invalid_chunk
        )


@pytest.mark.unit
def test_duplicate_chunks(
    enricher,
    prepared_chunk
):

    with pytest.raises(
        ValueError,
        match="Chunk duplique"
    ):

        enricher.enrich_chunks([

            prepared_chunk,

            prepared_chunk
        ])


@pytest.mark.unit
def test_qdrant_payload(
    enricher,
    prepared_chunk
):

    result = enricher.enrich_chunk(
        prepared_chunk
    )

    payload = result.to_qdrant_payload()

    assert payload["chunk_type"] == "text"

    assert payload["chunk_id"] == prepared_chunk.chunk_id

    assert "access_groups" in payload

    assert "source_references" in payload