from legal_rag.ingestion.scan_models import Marker, PageRole
from legal_rag.ingestion.text_signals import (
    assign_roles,
    assign_schedules,
    count_section_starts,
    garbled_count,
    long_token_ratio,
    page_markers,
    schedule_heading,
    assign_schedules
)


def test_long_token_ratio_finds_glued_words():
    assert long_token_ratio(["the", "personwhogavetheprovocation"]) == 0.5


def test_long_token_ration_empty_page():
    assert long_token_ratio([]) == 0.0


def test_long_token_ratio_exactly_max_len_is_not_long():
    word_25 = "a" * 25
    word_26 = "a" * 26
    assert long_token_ratio([word_25]) == 0.0
    assert long_token_ratio([word_26]) == 1.0


def test_garbled_count_mixed():
    assert garbled_count("ab(cid:12)c\ufffd") == 2


def test_garbled_count_clean_text():
    assert garbled_count("clean text") == 0


def test_garbled_count_many_cids():
    assert garbled_count("(cid:1)(cid:22)(cid:333)") == 3


def test_garbled_count_lookalike_is_not_garbled():
    assert garbled_count("see sub-section (1) of section 2, cid") == 0


def test_section_starts_two_lines():
    assert count_section_starts("1. Short title.\n2. Definitions.") == 2


def test_section_starts_with_subsection():
    assert count_section_starts("122. (1) Whoever voluntarily") == 1


def test_section_starts_with_letter_suffix():
    assert count_section_starts("43A. Power to remove difficulties.") == 1


def test_subsection_alone_is_not_a_section():
    assert count_section_starts("(1) This Act may be called") == 0


def test_decimal_number_is_not_a_section():
    assert count_section_starts("10.5 rupees is the fine") == 0


def test_year_is_not_a_section():
    assert count_section_starts("2023. The year of enactment") == 0


def test_known_limitation_side_title_first():
    assert count_section_starts("Voluntarily 122. (1) Whoever") == 0


def test_markers_toc():
    assert Marker.TOC_START in page_markers(
        "THE ACT\nARRANGEMENT OF SECTIONS\nCHAPTER I"
    )


def test_markers_enactment():
    assert Marker.ENACTMENT in page_markers(
        "BE it enacted by Parliament in the Seventy-fourth Year"
    )


def test_markers_schedule_heading():
    assert Marker.SCHEDULE_START in page_markers(
        "THE SCHEDULE\n[See section 33 (1)]")


def test_markers_first_schedule_heading():
    assert Marker.SCHEDULE_START in page_markers(
        "THE FIRST SCHEDULE\nCLASSIFICATION OF OFFENCES"
    )


def test_markers_schedule_reference_is_ignored():
    assert Marker.SCHEDULE_START not in page_markers(
        "as specified in the First Schedule"
    )


def test_markers_objects():
    assert Marker.OBJECTS in page_markers(
        "STATEMENT OF OBJECTS AND REASONS\nDigital transactions"
    )


def test_markers_plain_body_page_has_none():
    assert page_markers("122. (1) Whoever voluntarily causes hurt") == []


def test_roles_full_act():
    M = Marker
    R = PageRole
    pages = [
        [],
        [M.ABBREVIATIONS],
        [M.TOC_START],
        [],
        [M.ENACTMENT],
        [],
        [M.SCHEDULE_START],
        [],
        [M.OBJECTS],
    ]
    assert assign_roles(pages) == [
        R.FRONT_MATTER,
        R.FRONT_MATTER,
        R.TOC,
        R.TOC,
        R.BODY,
        R.BODY,
        R.SCHEDULE,
        R.SCHEDULE,
        R.BACK_MATTER,
    ]


def test_roles_toc_mentioning_schedule_stays_toc():
    # the page-4 trap you saw in demo.py
    pages = [[Marker.TOC_START], [Marker.SCHEDULE_START], [Marker.ENACTMENT]]
    assert assign_roles(pages) == [PageRole.TOC, PageRole.TOC, PageRole.BODY]


def test_long_token_ratio_ignores_form_blanks():
    # real token from BNSS page 191 (a blank form): dots, not glued letters
    blank = "the..............................................day......................"
    assert long_token_ratio([blank]) == 0.0


def test_long_token_ratio_ignores_underscore_lines():
    assert long_token_ratio(["_" * 300]) == 0.0


def test_long_token_ratio_catches_glued_words_with_punctuation():
    # real token from BNS page 40 at x_tolerance=3
    glued = "(a)A,apoliceofficer,torturesZinordertoinduceZtoconfessthathecommitteda"
    assert long_token_ratio([glued]) == 1.0


def test_schedule_heading_first():
    assert schedule_heading(
        "THE FIRST SCHEDULE\nCLASSIFICATION OF OFFENCES") == "FIRST"


def test_schedule_heading_second():
    assert schedule_heading("THE SECOND SCHEDULE\nFORMS") == "SECOND"


def test_schedule_heading_plain():
    assert schedule_heading("THE SCHEDULE\n[See section 33 (1)]") == "THE"


def test_schedule_heading_reference_in_body_is_none():
    assert schedule_heading("as specified in the First Schedule") is None


def test_schedule_heading_body_page_is_none():
    assert schedule_heading("122. (1) Whoever voluntarily causes hurt") is None


def test_assign_schedules_fills_down():
    R = PageRole
    roles = [R.BODY, R.SCHEDULE, R.SCHEDULE, R.SCHEDULE, R.SCHEDULE]
    headings = [None, "FIRST", None, "SECOND", None]
    assert assign_schedules(headings, roles) == [
        None, "FIRST", "FIRST", "SECOND", "SECOND"]


def test_assign_schedules_ignores_heading_in_contents():
    R = PageRole
    roles = [R.TOC, R.BODY, R.SCHEDULE]
    headings = ["THE", None, "THE"]
    assert assign_schedules(headings, roles) == [None, None, "THE"]
