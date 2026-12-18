import pytest

from backend.preprocessing.layout_analyzer import (
    LayoutAnalyzer
)

from backend.schemas.preprocessing import (
    LayoutBlock,
    LayoutType
)


pytestmark = pytest.mark.unit


@pytest.fixture
def analyzer():

    instance = LayoutAnalyzer()

    instance.header_ratio = 0.10

    instance.footer_ratio = 0.10

    instance.repeat_ratio = 0.30

    instance.min_repeat_pages = 3

    return instance


def make_block(
    text,
    page=1,
    bbox=None,
    source_type="native_text"
):

    return LayoutBlock(

        source_id=f"TEST:{page}:{text}",

        document_id="TEST-DOC-001",

        revision="1.0",

        page_number=page,

        text=text,

        bbox=bbox or [50, 100, 500, 150],

        source_type=source_type,

        access_groups=["maintenance"]
    )


def test_header_zone(analyzer):

    block = make_block(
        "Manuel SAN",
        bbox=[50, 10, 500, 30]
    )

    assert analyzer.get_spatial_zone(

        block,

        [0, 0, 600, 800]

    ) == "top"


def test_footer_zone(analyzer):

    block = make_block(
        "Page 1",
        bbox=[50, 760, 500, 790]
    )

    assert analyzer.get_spatial_zone(

        block,

        [0, 0, 600, 800]

    ) == "bottom"


def test_numbered_heading(analyzer):

    assert analyzer.detect_heading_level(
        "2. Architecture SAN"
    ) == 1


def test_subheading(analyzer):

    assert analyzer.detect_heading_level(
        "2.1 Composants"
    ) == 2


def test_caption(analyzer):

    assert analyzer.is_caption(
        "FIG-03 : Architecture SAN"
    )


def test_page_signature(analyzer):

    assert analyzer.normalize_signature(
        "Page 1"
    ) == analyzer.normalize_signature(
        "Page 9"
    )


def test_repeated_footer(analyzer):

    blocks = [

        make_block(

            f"MaintiDoc - Page {page}",

            page=page,

            bbox=[50, 760, 500, 790]
        )

        for page in range(1, 5)
    ]

    bounds = {

        page: [0, 0, 600, 800]

        for page in range(1, 5)
    }

    results = analyzer.analyze_document(
        blocks,
        bounds
    )

    assert all(

        block.layout_type == LayoutType.FOOTER

        for block in results
    )

    assert all(

        not block.include_in_chunking

        for block in results
    )


def test_unique_header_preserved(analyzer):

    block = make_block(

        "Architecture du systeme",

        bbox=[50, 10, 500, 30]
    )

    results = analyzer.analyze_document(

        [block],

        {1: [0, 0, 600, 800]}
    )

    assert results[0].include_in_chunking


def test_section_assignment(analyzer):

    blocks = [

        make_block(
            "1. Architecture SAN",
            bbox=[50, 100, 500, 120]
        ),

        make_block(
            "Le systeme contient des composants.",
            bbox=[50, 130, 500, 180]
        )
    ]

    results = analyzer.analyze_document(

        blocks,

        {1: [0, 0, 600, 800]}
    )

    assert results[1].section_title == (
        "1. Architecture SAN"
    )


def test_ocr_not_classified_as_heading(analyzer):

    block = make_block(

        "CONTROLEUR SAN",

        source_type="ocr_text"
    )

    results = analyzer.analyze_document(

        [block],

        {1: [0, 0, 600, 800]}
    )

    assert results[0].layout_type == LayoutType.BODY

    assert results[0].include_in_chunking