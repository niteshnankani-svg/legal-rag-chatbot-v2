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


def test_bnss_section_359_tables_are_rows_not_text():
    path = Path("data/raw/bnss_2023.pdf")
    if not path.exists():
        pytest.skip("Act PDFs are not stored in git")
    elements, rows = load_act(path, "BNSS")
    first = [r for r in rows if r.schedule == "359(1)"]
    second = [r for r in rows if r.schedule == "359(2)"]
    assert (len(first), len(second)) == (37, 13)
    theft = next(r for r in first if r.cells[1] == "303(2)")
    assert theft.cells == [
        "Theft.", "303(2)", "The owner of the property stolen."]
    vocab = build_vocabulary([e.text for e in elements])
    section = next(b for b in stitch_act("BNSS", elements, vocab)
                   if b.kind == BlockKind.SECTION and b.number == "359")
    assert "Enticing" not in section.text            # table rows no longer mixed in
    assert "(9) No offence shall be compounded" in section.text
