from collections import Counter

from legal_rag.ingestion.parse_models import BlockKind, Element, ElementKind, TableRow
from legal_rag.ingestion.stitch import join_lines, repair_cell, stitch_act, stitch_rows

VOCAB = Counter({"imprisonment": 40, "non-cognizable": 9,
                "property": 5, "mark": 3})


def line(text: str, page: int, top: float, x0: float = 118,
         kind: ElementKind = ElementKind.LAW_LINE) -> Element:
    return Element(act="BNS", page_num=page, kind=kind, text=text, top=top, x0=x0)


def test_join_lines_plain_space():
    assert join_lines("Whoever does", "any act",
                      VOCAB) == "Whoever does any act"


def test_join_lines_drops_hyphen_when_act_uses_whole_word():
    assert join_lines("with imprison-", "ment for life",
                      VOCAB) == "with imprisonment for life"


def test_join_lines_keeps_hyphen_for_compounds():
    assert join_lines("a false property-", "mark",
                      VOCAB) == "a false property-mark"


def test_repair_cell():
    assert repair_cell("imprison- ment or non- cognizable", VOCAB) == \
        "imprisonment or non-cognizable"


def test_section_crosses_page_and_keeps_side_title():
    elements = [
        line("CHAPTER XIX", 97, 643, x0=266),
        line("OF CRIMINAL INTIMIDATION, INSULT, ETC.", 97, 660, x0=176),
        line("351. (1) Whoever threatens", 97, 700),
        line("Criminal", 97, 697, x0=60, kind=ElementKind.SIDE_TITLE),
        line("intimidation.", 97, 709, x0=60, kind=ElementKind.SIDE_TITLE),
        line("another with injury", 98, 84),           # next page, mid-section
        # running page number: dropped
        line("98", 98, 64, x0=295),
    ]
    blocks = stitch_act("BNS", elements, VOCAB)
    chapter, section = blocks
    assert chapter.kind == BlockKind.CHAPTER and chapter.number == "XIX"
    assert chapter.title == "OF CRIMINAL INTIMIDATION, INSULT, ETC."
    assert section.number == "351" and section.title == "Criminal intimidation."
    assert section.text == "351. (1) Whoever threatens another with injury"
    assert (section.start_page, section.end_page) == (97, 98)


def test_subheading_and_glued_section_number():
    elements = [
        line("Of hurt", 38, 300, x0=282),
        line("114.Whoever causes bodily pain", 38, 320),
    ]
    sub, section = stitch_act("BNS", elements, VOCAB)
    assert sub.kind == BlockKind.SUBHEADING and sub.title == "Of hurt"
    assert section.number == "114"


def test_page_start_row_gets_section_number():
    rows = [
        TableRow(act="BNSS", page_num=158, schedule="FIRST",
                 cells=["56", "a", "", "", "", ""]),
        TableRow(act="BNSS", page_num=159, schedule="FIRST", cells=["", "If the", "", "", "", ""],
                 is_continuation=True),
    ]
    stitched = stitch_rows(rows, VOCAB)
    assert stitched[1].cells[0] == "56"
    assert not stitched[1].is_continuation


def test_long_subheading_left_of_190_is_found():
    elements = [
        line("C.—Urgent cases of nuisance or apprehended danger", 49, 300, x0=187),
        line("163. (1) In cases where", 49, 320),
    ]
    sub, _ = stitch_act("BNSS", elements, VOCAB)
    assert sub.kind == BlockKind.SUBHEADING


def test_lowercase_last_line_of_a_section_is_not_a_subheading():
    elements = [
        line("12. Whoever does", 9, 280),
        line("to be triable.", 9, 300, x0=166),
        line("13. Every person", 9, 320),
    ]
    blocks = stitch_act("BNSS", elements, VOCAB)
    assert [b.kind for b in blocks] == [BlockKind.SECTION, BlockKind.SECTION]
    assert blocks[0].text == "12. Whoever does to be triable."
