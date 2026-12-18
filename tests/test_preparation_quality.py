import pytest

from backend.preprocessing.quality_validator import (
    PreparationQualityValidator
)


class FakeTokenizer:

    def count_tokens(self, text):

        return 12


@pytest.fixture
def validator(document_metadata):

    return PreparationQualityValidator(

        document_metadata=document_metadata,

        source_sha256="a" * 64,

        total_pages=5,

        tokenizer=FakeTokenizer()
    )


@pytest.mark.unit
def test_valid_chunk(
    validator,
    enriched_chunk
):

    result = validator.validate([
        enriched_chunk
    ])

    assert result["is_valid"] is True

    assert result["total_errors"] == 0


@pytest.mark.unit
def test_empty_chunks(validator):

    result = validator.validate([])

    assert result["is_valid"] is False


@pytest.mark.unit
def test_duplicate_chunks(
    validator,
    enriched_chunk
):

    result = validator.validate([

        enriched_chunk,

        enriched_chunk
    ])

    assert result["is_valid"] is False


@pytest.mark.unit
def test_invalid_sha256(
    validator,
    enriched_chunk
):

    invalid_chunk = enriched_chunk.model_copy(

        update={
            "source_sha256": "b" * 64
        }
    )

    result = validator.validate([
        invalid_chunk
    ])

    assert result["is_valid"] is False


@pytest.mark.unit
def test_invalid_page(
    validator,
    enriched_chunk
):

    invalid_chunk = enriched_chunk.model_copy(

        update={
            "page_numbers": [99]
        }
    )

    result = validator.validate([
        invalid_chunk
    ])

    assert result["is_valid"] is False


@pytest.mark.unit
def test_invalid_token_count(
    validator,
    enriched_chunk
):

    invalid_chunk = enriched_chunk.model_copy(

        update={
            "token_count": 100
        }
    )

    result = validator.validate([
        invalid_chunk
    ])

    assert result["is_valid"] is False


@pytest.mark.unit
def test_invalid_access_groups(
    validator,
    enriched_chunk
):

    invalid_chunk = enriched_chunk.model_copy(

        update={
            "access_groups": ["unknown"]
        }
    )

    result = validator.validate([
        invalid_chunk
    ])

    assert result["is_valid"] is False


@pytest.mark.unit
def test_missing_references(
    validator,
    enriched_chunk
):

    invalid_chunk = enriched_chunk.model_copy(

        update={
            "source_references": []
        }
    )

    result = validator.validate([
        invalid_chunk
    ])

    assert result["is_valid"] is False


@pytest.mark.unit
def test_short_chunk_warning(
    validator,
    enriched_chunk
):

    result = validator.validate([
        enriched_chunk
    ])

    assert result["is_valid"] is True

    assert result["total_warnings"] > 0