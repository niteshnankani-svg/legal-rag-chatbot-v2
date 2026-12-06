from legal_rag.answer.generate import check_citations, sections_block
from legal_rag.retrieval.search_law import FoundSection


def src(sid: str, reason: str = "search") -> FoundSection:
    return FoundSection(id=sid, act=sid.split("-")[0], number="", title="t", text="x", reason=reason)


GIVEN = [src("BNS-318"), src("DPDP-5"), src("DPDP-40"), src("BNSS-FIRST-383", "schedule")]


def test_sub_sections_and_lists_count_as_their_sections():
    cited, invalid = check_citations("[BNS-318(1)(a)] and [DPDP-5(1), DPDP-40]", GIVEN)
    assert cited == ["BNS-318", "DPDP-5", "DPDP-40"] and invalid == []


def test_schedule_row_ids_are_recognised():
    assert check_citations("Bailable [BNSS-FIRST-383].", GIVEN) == (["BNSS-FIRST-383"], [])


def test_made_up_citation_is_caught_even_with_a_sub_section():
    assert check_citations("See [BNS-999(2)].", GIVEN)[1] == ["BNS-999"]


def test_ordinary_brackets_are_ignored():
    assert check_citations("[see below] [1]", GIVEN) == ([], [])


def test_schedule_rows_are_marked_for_the_model():
    assert 'reason="schedule"' in sections_block([src("BNSS-FIRST-383", "schedule")])
