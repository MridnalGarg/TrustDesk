from app.services.knowledge_service import (
    TextBlock,
    is_section_heading,
    normalize_heading,
    validate_extraction_quality,
)


def test_section_heading_normalizes_pdf_punctuation():
    assert is_section_heading("KEY FEATURES")
    assert normalize_heading("RESOURCES(") == "RESOURCES"


def test_quality_validation_filters_short_unusable_chunks():
    blocks = [
        TextBlock(
            text="This is meaningful extracted source text.",
            page_number=1,
            section_title="OBJECTIVE",
        )
    ]
    chunks = [
        {
            "content": "This is meaningful extracted source text.",
            "page_number": 1,
            "section_title": "OBJECTIVE",
        },
        {
            "content": "x",
            "page_number": 1,
            "section_title": "OBJECTIVE",
        },
    ]

    usable = validate_extraction_quality(blocks, chunks)

    assert usable == [chunks[0]]
