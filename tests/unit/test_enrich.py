from legal_rag.ingestion.enrich import enrich, references
from legal_rag.ingestion.parse_models import Section


def test_plain_reference_is_this_act():
    assert references("BNSS", "as provided in section 35, the officer") == [
        "BNSS-35"]


def test_named_act_lists_and_ranges():
    text = "under sections 147 to 149 or section 150 of the Bharatiya Nyaya Sanhita, 2023"
    assert set(references("BSA", text)) == {
        "BNS-147", "BNS-148", "BNS-149", "BNS-150"}


def test_that_sanhita_and_thereof_mean_the_last_law_named():
    text = ("sections 100 and 101 of the Bharatiya Nyaya Sanhita, 2023; that it did not "
            "fall within section 101 thereof, nor section 122 of the said Sanhita")
    assert references("BNSS", text) == ["BNS-100", "BNS-101", "BNS-122"]


def test_list_shares_the_law_named_at_its_end():
    text = "offences under section 64 and sub-section (3) of section 331 of the Bharatiya Nyaya Sanhita, 2023"
    assert references("BNSS", text) == ["BNS-64", "BNS-331"]


def test_following_sections_namely_names_the_law():
    text = ("punishable under any of the following sections of the Bharatiya Nyaya Sanhita, 2023, "
            "namely:— (i) sections 103 to 105 (both inclusive); (ii) section 307;")
    assert set(references("BNSS", text)) == {
        "BNS-103", "BNS-104", "BNS-105", "BNS-307"}


def test_excluded_section_is_left_out():
    text = "sections 206 to 209 (both inclusive but excluding section 208) of the Bharatiya Nyaya Sanhita"
    assert set(references("BNSS", text)) == {"BNS-206", "BNS-207", "BNS-209"}


def test_other_laws_are_left_out():
    assert references(
        "BNS", "section 3 of the General Clauses Act, 1897") == []


def section(act: str, number: str, text: str, title: str = "A title.") -> Section:
    return Section(act=act, number=number, title=title, text=text, start_page=1, end_page=1,
                   chapter_number="I", chapter_title="PRELIMINARY")


def test_enrich_drops_self_missing_and_amending_sections():
    sections = [
        section("DPDP", "8", "8. as in section 8 and section 99 and section 9."),
        section("DPDP", "9", "9. Some text."),
        section("DPDP", "44", "44. section 9 shall be omitted.",
                title="Amendments to certain Acts."),
    ]
    first, _, amending = enrich(sections)
    # 8 is itself, 99 does not exist
    assert first.cross_refs == ["DPDP-9"]
    assert amending.cross_refs == []
