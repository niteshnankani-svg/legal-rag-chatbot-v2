from legal_rag.ingestion.text_signals import long_token_ratio


def test_long_token_ratio_finds_glued_words():
    assert long_token_ratio(["the", "personwhogavetheprovocation"]) == 0.5


def test_long_token_ration_empty_page():
    assert long_token_ratio([]) == 0.0


def test_long_token_ratio_exactly_max_len_is_not_long():
    word_25 = "a" * 25
    word_26 = "a" * 26
    assert long_token_ratio([word_25]) == 0.0
    assert long_token_ratio([word_26]) == 1.0
