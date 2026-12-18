import pytest

from backend.preprocessing.text_cleaner import (
    TextCleaner
)


pytestmark = pytest.mark.unit


@pytest.fixture
def cleaner():

    return TextCleaner()


def test_normalize_spaces(cleaner):

    assert cleaner.clean_text(
        "  Systeme    SAN  "
    ) == "Systeme SAN"


def test_unicode_normalization(cleaner):

    assert cleaner.clean_text(
        "Cafe\u0301"
    ) == "Café"


def test_ligatures(cleaner):

    assert cleaner.clean_text(
        "con\ufb01guration"
    ) == "configuration"


def test_control_characters(cleaner):

    assert cleaner.clean_text(
        "SAN\x00 2000"
    ) == "SAN 2000"


def test_invisible_characters(cleaner):

    assert cleaner.clean_text(
        "Main\u200btiDoc"
    ) == "MaintiDoc"


def test_soft_hyphens(cleaner):

    assert cleaner.clean_text(
        "configu\u00ad\nration"
    ) == "configuration"


def test_preserve_technical_identifiers(cleaner):

    text = "SAN-LAB-2000 FIG-03 10.0.0.1 220 V"

    assert cleaner.clean_text(text) == text


def test_preserve_paragraphs(cleaner):

    assert cleaner.clean_text(
        "Section 1\n\n\nSection 2"
    ) == "Section 1\n\nSection 2"


def test_empty_text(cleaner):

    result = cleaner.clean("   ")

    assert result.is_empty is True

    assert result.cleaned_text == ""


def test_cleaning_idempotence(cleaner):

    text = "  MaintiDoc   SAN\n\n\nTest  "

    first_result = cleaner.clean_text(text)

    second_result = cleaner.clean_text(
        first_result
    )

    assert first_result == second_result


def test_cleaning_statistics(cleaner):

    result = cleaner.clean(
        "  SAN    2000  "
    )

    assert result.original_length > (
        result.cleaned_length
    )

    assert result.removed_characters > 0

    assert result.operations


def test_invalid_input(cleaner):

    with pytest.raises(TypeError):

        cleaner.clean(None)