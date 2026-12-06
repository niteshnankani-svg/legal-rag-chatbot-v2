from legal_rag.api import main


def test_rate_limit_blocks_the_21st_question_in_a_minute():
    main._recent.clear()
    assert all(main.allow("1.2.3.4") for _ in range(main.RATE_LIMIT))
    assert not main.allow("1.2.3.4")
    assert main.allow("5.6.7.8")                                       # other users unaffected
