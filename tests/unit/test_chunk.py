from collections import Counter

from legal_rag.ingestion.chunk import (
    MAX_WORDS,
    chunk_rows,
    row_refers_to,
    row_text,
    split_text,
    subsections_per_piece,
    words,
)
from legal_rag.ingestion.parse_models import TableRow


def test_short_text_stays_whole():
    assert split_text("103. (1) Whoever commits murder shall be punished.") == \
        ["103. (1) Whoever commits murder shall be punished."]


def test_long_text_cut_at_subsections_never_over_limit():
    text = "5. (1) " + "word " * 150 + "end. (2) " + "word " * 150 + "end."
    pieces = split_text(text)
    assert len(pieces) == 2
    assert pieces[1].startswith("(2)")
    assert all(words(p) <= MAX_WORDS for p in pieces)


def test_reference_to_a_subsection_is_not_a_cut_point():
    text = "7. " + "word " * 200 + \
        "under sub-section (1) of section 3 " + "word " * 100
    assert not any(p.startswith("(1)") for p in split_text(text))


def test_lead_in_is_repeated_on_every_piece():
    text = "196. (1) Whoever— (a) " + "word " * \
        200 + "; or (b) " + "word " * 200
    pieces = split_text(text)
    assert len(pieces) == 2
    assert pieces[0].startswith("196. (1) Whoever— … (a)")
    # (b) keeps the words that explain it
    assert pieces[1].startswith("(1) Whoever— … (b)")


def test_no_words_lost():
    text = "9. (1) Whoever— (a) " + "alpha " * 180 + \
        "; (b) " + "beta " * 180 + ". (2) gamma."
    original = Counter(text.split())
    chunked = Counter(w for p in split_text(text)
                      for w in p.split() if w != "…")
    assert not original - chunked


def test_subsections_per_piece_inherits_the_running_one():
    text = "8. (1) aaa. (2) bbb. ccc. (3) ddd."
    # piece 2 starts inside (2)
    pieces = ["8. (1) aaa. (2) bbb.", "ccc. (3) ddd."]
    assert subsections_per_piece(text, pieces) == [
        ["(1)", "(2)"], ["(2)", "(3)"]]


def test_numbered_list_inside_a_clause_is_not_a_subsection():
    text = "4. The punishments are— (c) Imprisonment, namely:— (1) Rigorous; (2) Simple;"
    assert subsections_per_piece(text, [text]) == [[]]


def row(cells: list[str], schedule: str = "FIRST", act: str = "BNSS") -> TableRow:
    return TableRow(act=act, page_num=181, schedule=schedule, cells=cells)


def test_row_text_names_every_column():
    text = row_text(row(["303(2)", "Theft.", "3 years",
                    "Cognizable.", "Non-bailable.", "Any Magistrate."]))
    assert text.startswith(
        "Section: 303(2) | Offence: Theft. | Punishment: 3 years")


def test_condition_row_gets_its_offence():
    rows = [row(["303(2)", "Theft.", "3 years", "Cognizable.", "Non-bailable.", "Any Magistrate."]),
            row(["303(2)", "Where value of property is less than 5,000 rupees.", "1 year",
                 "Non-cognizable.", "Bailable.", "Any Magistrate."])]
    second = chunk_rows(rows)[1]
    assert "Offence: Theft. … Where value of property" in second.text
    assert second.id == "BNSS-FIRST-2"
    assert second.refers_to == ["BNS-303"]


def test_row_refers_to():
    assert row_refers_to(row(["Wrongfully restraining.", "126(2), 127(2)", "The person."],
                             schedule="359(1)")) == ["BNS-126", "BNS-127"]
    assert row_refers_to(row(["1.", "Breach ... under sub-section (5) of section 8.", "250 crore"],
                             schedule="THE", act="DPDP")) == ["DPDP-8"]


def test_table_inside_a_section_belongs_to_that_section():
    chunk = chunk_rows(
        [row(["Theft.", "303(2)", "The owner."], schedule="359(1)")])[0]
    assert chunk.section_id == "BNSS-359"
