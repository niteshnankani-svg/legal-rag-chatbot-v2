import pytest
from legal_rag.ingestion.parse import group_lines
from legal_rag.ingestion.parse import group_lines, read_act_info


def word(text: str, x0: float, top: float) -> dict[str, object]:
    return {"text": text, "x0": x0, "top": top}


def test_words_on_one_line_read_left_to_right():
    lines = group_lines([word("world", 160, 400), word("hello", 118, 400)])
    assert [line.text for line in lines] == ["hello world"]


def test_two_lines_in_top_to_bottom_order():
    lines = group_lines([word("second", 118, 412), word("first", 118, 400)])
    assert [line.text for line in lines] == ["first", "second"]


def test_small_height_difference_is_same_line():
    lines = group_lines([word("a", 118, 412.4), word("b", 130, 413.9)])
    assert len(lines) == 1


def test_line_starts_at_leftmost_word():
    lines = group_lines([word("Whoever", 155, 400), word("125.", 142, 400)])
    assert lines[0].x0 == 142


def test_no_words_no_lines():
    assert group_lines([]) == []


BNSS_HEADER = [
    "THE BHARATIYA NAGARIK SURAKSHA SANHITA, 2023",
    "NO. 46 OF 2023",
    "[25th December, 2023.]",
    "An Act to consolidate and amend the law relating to Criminal Procedure.",
]


def test_read_act_info_bnss():
    info = read_act_info("BNSS", BNSS_HEADER)
    assert info.title == "THE BHARATIYA NAGARIK SURAKSHA SANHITA, 2023"
    assert info.act_number == "46 of 2023"
    assert info.enacted_on == "25th December, 2023"
    assert info.long_title.startswith("An Act to consolidate")


def test_long_title_over_two_lines_is_joined():
    header = BNSS_HEADER[:3] + ["An Act to consolidate and amend",
                                "the law relating to Criminal Procedure."]
    info = read_act_info("BNSS", header)
    assert info.long_title == "An Act to consolidate and amend the law relating to Criminal Procedure."


def test_missing_act_number_fails_loudly():
    header = [BNSS_HEADER[0], BNSS_HEADER[2], BNSS_HEADER[3]]
    with pytest.raises(ValueError):
        read_act_info("BNSS", header)
