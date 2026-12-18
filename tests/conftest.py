import pytest
import pymupdf

from backend.schemas.ingestion import DocumentMetadata


@pytest.fixture
def document_metadata():

    return DocumentMetadata(
        document_id="TEST-DOC-001",
        filename="test_document.pdf",
        title="Document de test MaintiDoc",
        revision="1.0",
        language="fr",
        equipment_type="SAN",
        equipment_id="TEST-SAN-001",
        document_type="maintenance_manual",
        source="test",
        access_groups=[
            "maintenance",
            "administration"
        ],
        status="active"
    )


@pytest.fixture
def sample_pdf(tmp_path):

    pdf_path = tmp_path / "test_document.pdf"

    with pymupdf.open() as document:

        page = document.new_page()

        page.insert_text(
            (72, 72),
            "MaintiDoc - Document de test"
        )

        page.insert_text(
            (72, 110),
            "Systeme SAN de test."
        )

        document.save(pdf_path)

    return pdf_path

from backend.schemas.preprocessing import (
    PreparedChunk,
    EnrichedChunk,
    SourceReference,
    ChunkType
)


@pytest.fixture
def prepared_chunk(document_metadata):

    return PreparedChunk(

        chunk_id="CHK-TEST-001",

        document_id=document_metadata.document_id,

        revision=document_metadata.revision,

        chunk_type=ChunkType.TEXT,

        chunk_index=1,

        content="MaintiDoc est une plateforme documentaire.",

        token_count=12,

        source_ids=["SOURCE-TEST-001"],

        page_numbers=[1],

        equipment_type=document_metadata.equipment_type,

        equipment_id=document_metadata.equipment_id,

        access_groups=document_metadata.access_groups,

        storage_keys=[],

        metadata={}
    )


@pytest.fixture
def source_reference():

    return SourceReference(

        source_id="SOURCE-TEST-001",

        source_type="text",

        page_number=1,

        bbox=[10, 20, 200, 100],

        storage_key=None
    )


@pytest.fixture
def enriched_chunk(
    document_metadata,
    prepared_chunk,
    source_reference
):

    return EnrichedChunk(

        **prepared_chunk.model_dump(),

        document_title=document_metadata.title,

        document_type=document_metadata.document_type,

        language=document_metadata.language,

        source=document_metadata.source,

        source_sha256="a" * 64,

        original_storage_key="tests/document.pdf",

        source_references=[source_reference],

        reference_pages=[1]
    )