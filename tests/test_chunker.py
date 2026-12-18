import pytest

from backend.preprocessing.chunker import (
    MultimodalChunker
)

from backend.schemas.preprocessing import (
    LayoutBlock,
    LayoutType,
    ChunkType
)


pytestmark = pytest.mark.unit


@pytest.fixture(scope="module")
def tokenizer_instance():

    from backend.preprocessing.tokenizer import (
        BGEM3Tokenizer
    )

    return BGEM3Tokenizer()


@pytest.fixture
def chunker(
    document_metadata,
    tokenizer_instance,
    monkeypatch
):

    monkeypatch.setattr(

        "backend.preprocessing.chunker.BGEM3Tokenizer",

        lambda: tokenizer_instance
    )

    instance = MultimodalChunker(
        document_metadata
    )

    instance.chunk_size = 128

    instance.chunk_overlap = 16

    return instance


def make_block(
    metadata,
    text,
    source_id="TEST:TEXT:001",
    page=1,
    section="Architecture SAN"
):

    return LayoutBlock(

        source_id=source_id,

        document_id=metadata.document_id,

        revision=metadata.revision,

        page_number=page,

        text=text,

        source_type="native_text",

        section_title=section,

        access_groups=metadata.access_groups
    )


def test_token_count(chunker):

    assert chunker.count_tokens(
        "Architecture SAN"
    ) > 0


def test_empty_text(chunker):

    assert chunker.split_text("") == []


def test_short_text(chunker):

    text = "Architecture du système SAN."

    assert chunker.split_text(text) == [text]


def test_long_text(chunker):

    text = "Maintenance du système SAN. " * 500

    chunks = chunker.split_text(text)

    assert len(chunks) > 1

    assert all(

        chunker.count_tokens(chunk) <= 128

        for chunk in chunks
    )


def test_contextual_prefix(chunker):

    prefix = "Document : Manuel SAN"

    text = "Architecture SAN. " * 300

    chunks = chunker.split_text(
        text,
        prefix
    )

    assert all(

        chunker.count_tokens(

            chunker.combine(prefix, chunk)

        ) <= 128

        for chunk in chunks
    )


def test_text_chunking(
    chunker,
    document_metadata
):

    block = make_block(

        document_metadata,

        "Le système SAN contient des composants."
    )

    chunks = chunker.chunk_document(
        [block],
        [],
        []
    )

    assert len(chunks) == 1

    assert chunks[0].chunk_type == ChunkType.TEXT

    assert block.source_id in chunks[0].source_ids


def test_excluded_footer(
    chunker,
    document_metadata
):

    block = make_block(

        document_metadata,

        "Page 1"
    )

    block.layout_type = LayoutType.FOOTER

    block.include_in_chunking = False

    chunks = chunker.chunk_document(
        [block],
        [],
        []
    )

    assert chunks == []


def test_section_separation(
    chunker,
    document_metadata
):

    first = make_block(

        document_metadata,

        "Architecture du système.",

        source_id="TEST:001",

        section="Architecture"
    )

    second = make_block(

        document_metadata,

        "Maintenance du système.",

        source_id="TEST:002",

        section="Maintenance"
    )

    chunks = chunker.chunk_document(
        [first, second],
        [],
        []
    )

    assert len(chunks) == 2


def test_preserve_permissions(
    chunker,
    document_metadata
):

    block = make_block(

        document_metadata,

        "Document technique."
    )

    chunks = chunker.chunk_document(
        [block],
        [],
        []
    )

    assert chunks[0].access_groups == (
        document_metadata.access_groups
    )


def test_reject_invalid_permissions(
    chunker,
    document_metadata
):

    block = make_block(

        document_metadata,

        "Document technique."
    )

    block.access_groups = ["unauthorized"]

    with pytest.raises(ValueError):

        chunker.chunk_document(
            [block],
            [],
            []
        )


def test_deterministic_ids(
    chunker,
    document_metadata
):

    block = make_block(

        document_metadata,

        "Architecture SAN."
    )

    first = chunker.chunk_document(
        [block],
        [],
        []
    )

    second = chunker.chunk_document(
        [block],
        [],
        []
    )

    assert first[0].chunk_id == second[0].chunk_id