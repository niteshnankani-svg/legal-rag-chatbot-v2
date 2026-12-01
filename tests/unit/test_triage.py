from legal_rag.ingestion.scan_models import PageRole, PageScan, Route
from legal_rag.ingestion.triage import triage


def make_row(**overrides: object) -> PageScan:
    """A normal Gazette body page. Each test changes only what it's about."""
    values: dict[str, object] = dict(
        act="BNS", page_num=10, char_count=2000, word_count=300,
        long_token_ratio=0.0, garbled_count=0, section_starts=2,
        left_margin_words=0, right_margin_words=5, rotated_chars=0,
        has_rule_line=True, markers=[], role=PageRole.BODY,
    )
    values.update(overrides)
    return PageScan(**values)  # type: ignore[arg-type]


def test_normal_gazette_body():
    assert triage(make_row()) == Route.GAZETTE_BODY


def test_gazette_first_page():
    assert triage(make_row(page_num=1, has_rule_line=False)
                  ) == Route.FIRST_PAGE


def test_gazette_page_without_rule_line_goes_to_review():
    # like BNS page 102
    assert triage(make_row(has_rule_line=False)) == Route.REVIEW


def test_dpdp_body_is_gazette():
    assert triage(make_row(act="DPDP", has_rule_line=True)
                  ) == Route.GAZETTE_BODY


def test_dpdp_page_without_rule_line_goes_to_review():
    assert triage(make_row(act="DPDP", has_rule_line=False)) == Route.REVIEW


def test_front_and_back_matter_skipped():
    assert triage(make_row(role=PageRole.FRONT_MATTER)) == Route.SKIP
    assert triage(make_row(role=PageRole.BACK_MATTER)) == Route.SKIP


def test_toc_is_reference():
    assert triage(make_row(role=PageRole.TOC)) == Route.REFERENCE


def test_bnss_offences_table():
    row = make_row(act="BNSS", role=PageRole.SCHEDULE, schedule="FIRST")
    assert triage(row) == Route.TABLE


def test_bnss_forms_skipped():
    row = make_row(act="BNSS", role=PageRole.SCHEDULE, schedule="SECOND")
    assert triage(row) == Route.SKIP


def test_unknown_schedule_goes_to_review():
    row = make_row(act="BNS", role=PageRole.SCHEDULE, schedule="THIRD")
    assert triage(row) == Route.REVIEW


def test_garbled_page_is_expensive():
    assert triage(make_row(garbled_count=3)) == Route.EXPENSIVE


def test_empty_page_is_expensive():
    assert triage(make_row(char_count=0)) == Route.EXPENSIVE
