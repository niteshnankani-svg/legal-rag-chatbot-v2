@pytest.mark.skipif(not BNSS_PDF.exists(), reason="Act PDFs are not stored in git")
def test_bnss_versions_of_one_section_are_separate_rows():
    with pdfplumber.open(BNSS_PDF) as pdf:
        rows = parse_table_page(pdf.pages[188], "BNSS", 189, "FIRST")
    assert [r.cells[0] for r in rows] == [
        "356(3)", "356(3)", "356(4)", "356(4)", "357"]
    assert rows[0].cells[5] == "Court of Session."
    assert rows[1].cells[5] == "Magistrate of the first class."


@pytest.mark.skipif(not BNSS_PDF.exists(), reason="Act PDFs are not stored in git")
def test_bnss_line_ending_word_stays_in_punishment():
    with pdfplumber.open(BNSS_PDF) as pdf:
        rows = parse_table_page(pdf.pages[163], "BNSS", 164, "FIRST")
    assert rows[0].cells[2] == "Imprisonment for life, or as above."
    assert rows[0].cells[3] == "Cognizable."
