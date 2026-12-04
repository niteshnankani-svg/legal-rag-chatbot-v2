"""Clean (Step 5): small, measured text fixes on parsed pieces.

What: straighten curly quotes, and write section numbers one way ("58(a)").
Why: search must match what users type ("cognizable", "58(a)"); measured on
     all four Acts, these were the only problems worth a rule (D33).
Fails: never; text that needs no fix comes back unchanged.
"""
import re

from legal_rag.ingestion.parse_models import Element, TableRow

# Curly quotes -> straight ones, so a search for "cognizable" matches.
QUOTES = str.maketrans({"\u201c": '"', "\u201d": '"',
                       "\u2018": "'", "\u2019": "'"})

# "58 (a)" -> "58(a)": a section number followed by a space and a bracket.
SECTION_SPACE = re.compile(r"^(\d+[A-Z]?)\s+\(")


def clean_text(text: str) -> str:
    """Straighten curly quotes. Dashes are kept: '—' is part of legal style."""
    return text.translate(QUOTES)


def clean_section_number(cell: str) -> str:
    """Write a table section number one way: '58 (a)' becomes '58(a)'."""
    return SECTION_SPACE.sub(r"\1(", cell)


def clean_element(element: Element) -> Element:
    """Return a cleaned copy (Elements are frozen, so we never edit in place)."""
    return element.model_copy(update={"text": clean_text(element.text)})


def clean_row(row: TableRow) -> TableRow:
    """Clean every cell; the first cell also gets the section-number rule."""
    cells = [clean_text(cell) for cell in row.cells]
    if cells:
        cells[0] = clean_section_number(cells[0])
    return row.model_copy(update={"cells": cells})
