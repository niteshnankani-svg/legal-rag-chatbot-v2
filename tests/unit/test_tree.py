import pytest

from legal_rag.ingestion.parse_models import Block, BlockKind
from legal_rag.ingestion.tree import build_tree


def block(kind: BlockKind, number: str | None = None, title: str = "") -> Block:
    return Block(act="BSA", kind=kind, number=number, title=title, text="",
                 start_page=1, end_page=1)


def test_sections_get_part_chapter_and_subheading():
    blocks = [
        block(BlockKind.PREAMBLE),
        block(BlockKind.PART, "II"),
        block(BlockKind.CHAPTER, "II", "RELEVANCY OF FACTS"),
        block(BlockKind.SECTION, "3", "Evidence may be given of facts in issue."),
        block(BlockKind.SUBHEADING, title="Admissions"),
        block(BlockKind.SECTION, "15", "Admission defined."),
        block(BlockKind.CHAPTER, "III", "FACTS WHICH NEED NOT BE PROVED"),
        block(BlockKind.SECTION, "51",
              "Fact judicially noticeable need not be proved."),
    ]
    s3, s15, s51 = build_tree(blocks)
    assert s3.path == "BSA > PART II > Chapter II > Section 3"
    assert s15.path == "BSA > PART II > Chapter II > Admissions > Section 15"
    # new chapter clears the sub-heading
    assert s51.subheading is None
    assert s51.chapter_title == "FACTS WHICH NEED NOT BE PROVED"


def test_section_before_any_chapter_is_an_error():
    with pytest.raises(ValueError):
        build_tree([block(BlockKind.SECTION, "1", "Short title.")])
