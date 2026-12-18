import pytest

from backend.preprocessing.table_processor import (
    TableProcessor
)

from backend.schemas.ingestion import (
    ExtractedElement,
    ElementType
)


pytestmark = pytest.mark.unit


@pytest.fixture
def processor(document_metadata):

    return TableProcessor(
        document_metadata
    )


@pytest.fixture
def table(document_metadata):

    return ExtractedElement(

        element_id="TEST:TABLE:001",

        document_id=document_metadata.document_id,

        revision=document_metadata.revision,

        element_type=ElementType.TABLE,

        page_number=1,

        element_index=1,

        equipment_type=document_metadata.equipment_type,

        equipment_id=document_metadata.equipment_id,

        access_groups=document_metadata.access_groups,

        bbox=[50, 100, 500, 300],

        storage_key="test/table.json",

        metadata={

            "headers": [
                "Composant",
                "Etat"
            ],

            "rows": [

                ["Composant", "Etat"],

                ["Controleur A", "Actif"],

                ["Controleur B", "Standby"]
            ]
        }
    )


def test_clean_cell(processor):

    assert processor.clean_cell(
        "  Controleur   A "
    ) == "Controleur A"


def test_missing_cell(processor):

    assert processor.clean_cell(None) is None


def test_empty_header(processor):

    assert processor.normalize_headers(
        ["Composant", None]
    ) == ["Composant", "Colonne_2"]


def test_duplicate_headers(processor):

    assert processor.normalize_headers(
        ["Etat", "Etat"]
    ) == ["Etat", "Etat_2"]


def test_normalize_row(processor):

    assert processor.normalize_row(

        ["Controleur A"],

        2

    ) == ["Controleur A", None]


def test_invalid_row(processor):

    with pytest.raises(ValueError):

        processor.normalize_row(

            ["A", "B", "C"],

            2
        )


def test_linearize_row(processor):

    result = processor.linearize_row(

        ["Composant", "Etat"],

        ["Controleur A", "Actif"]
    )

    assert result == (
        "Composant : Controleur A ; Etat : Actif"
    )


def test_process_table(processor, table):

    result = processor.process_table(
        table,
        []
    )

    assert result.row_count == 2

    assert result.column_count == 2

    assert len(result.rows) == 2


def test_markdown_generation(processor, table):

    result = processor.process_table(
        table,
        []
    )

    assert "| Composant | Etat |" in result.markdown

    assert "| Controleur A | Actif |" in result.markdown


def test_preserve_access_groups(processor, table):

    result = processor.process_table(
        table,
        []
    )

    assert result.access_groups == table.access_groups


def test_reject_invalid_permissions(processor, table):

    table.access_groups = ["unauthorized"]

    with pytest.raises(ValueError):

        processor.process_table(
            table,
            []
        )


def test_preserve_duplicate_rows(processor, table):

    table.metadata["rows"].append(
        ["Controleur A", "Actif"]
    )

    result = processor.process_table(
        table,
        []
    )

    assert result.row_count == 3

    assert result.warnings


def test_preserve_missing_values(processor, table):

    table.metadata["rows"].append(
        ["Controleur C", None]
    )

    result = processor.process_table(
        table,
        []
    )

    assert result.rows[-1].structured_data["Etat"] is None