from legal_rag.ingestion.parse import group_lines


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
