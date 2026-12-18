import pytest
import pymupdf

from backend.preprocessing.caption_matcher import (
    CaptionMatcher
)

from backend.schemas.ingestion import (
    ExtractedElement,
    ElementType
)

from backend.schemas.preprocessing import (
    LayoutBlock,
    LayoutType
)


pytestmark = pytest.mark.unit


@pytest.fixture
def matcher(document_metadata):

    instance = CaptionMatcher(
        document_metadata
    )

    instance.max_distance = 100

    instance.min_score = 0.50

    instance.min_horizontal_overlap = 0.30

    return instance


@pytest.fixture
def image(document_metadata):

    return ExtractedElement(

        element_id="TEST:IMAGE:001",

        document_id=document_metadata.document_id,

        revision=document_metadata.revision,

        element_type=ElementType.IMAGE,

        page_number=1,

        element_index=1,

        bbox=[100, 100, 400, 300],

        equipment_type=document_metadata.equipment_type,

        equipment_id=document_metadata.equipment_id,

        access_groups=document_metadata.access_groups
    )


@pytest.fixture
def caption(document_metadata):

    return LayoutBlock(

        source_id="TEST:CAPTION:001",

        document_id=document_metadata.document_id,

        revision=document_metadata.revision,

        page_number=1,

        text="FIG-03 : Architecture SAN",

        bbox=[100, 310, 400, 330],

        source_type="native_text",

        access_groups=document_metadata.access_groups,

        layout_type=LayoutType.CAPTION
    )


def test_extract_figure_id(matcher):

    assert matcher.extract_figure_id(
        "FIG-03 : Architecture SAN"
    ) == "FIG-03"


def test_reject_table_caption(matcher):

    assert matcher.extract_figure_id(
        "Tableau 1 : Composants"
    ) is None


def test_horizontal_overlap(matcher):

    first = pymupdf.Rect(
        0, 0, 100, 100
    )

    second = pymupdf.Rect(
        50, 100, 150, 150
    )

    assert matcher.horizontal_overlap(
        first,
        second
    ) == 0.5


def test_vertical_distance(matcher):

    first = pymupdf.Rect(
        0, 0, 100, 100
    )

    second = pymupdf.Rect(
        0, 120, 100, 150
    )

    assert matcher.vertical_distance(
        first,
        second
    ) == (20.0, "below")


def test_valid_caption(matcher, image, caption):

    result = matcher.calculate_match(
        image,
        caption
    )

    assert result is not None

    assert result.figure_id == "FIG-03"

    assert result.score >= 0.50


def test_distant_caption(matcher, image, caption):

    caption.bbox = [100, 600, 400, 630]

    assert matcher.calculate_match(
        image,
        caption
    ) is None


def test_different_page(matcher, image, caption):

    caption.page_number = 2

    assert matcher.calculate_match(
        image,
        caption
    ) is None


def test_access_groups(matcher, image, caption):

    caption.access_groups = ["unauthorized"]

    assert matcher.calculate_match(
        image,
        caption
    ) is None


def test_unique_caption_assignment(
    matcher,
    image,
    caption
):

    second_image = image.model_copy(
        deep=True
    )

    second_image.element_id = "TEST:IMAGE:002"

    second_image.element_index = 2

    matches = matcher.match_captions(

        [image, second_image],

        [caption]
    )

    assert len(matches) == 1


def test_unmatched_image(matcher, image):

    results = matcher.enrich_images(

        [image],

        [],

        []
    )

    assert len(results) == 1

    assert results[0].caption is None

    assert results[0].matching_status == "unmatched"