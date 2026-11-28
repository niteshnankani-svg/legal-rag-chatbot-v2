from legal_rag.ingestion.text_signals import garbled_count, long_token_ratio
from legal_rag.ingestion.text_signals import count_section_starts, garbled_count, long_token_ratio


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
