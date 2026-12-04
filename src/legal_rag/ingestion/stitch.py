"""Stitch (Step 6): join page pieces into whole sections and headings.

What: walk every parsed line of an Act in reading order and build Blocks:
      PART / CHAPTER / SUBHEADING headings and numbered SECTIONs with their
      side titles, margin citations and text joined across pages.
Why: a section often starts on one page and ends on the next (76 of 102 BNS
     pages begin mid-section); later steps need whole sections.
Fails: never drops a law line; anything before the first heading is PREAMBLE.
"""
import re
from collections import Counter
from collections.abc import Iterable

from legal_rag.ingestion.parse_models import (
    Block,
    BlockKind,
    Element,
    ElementKind,
    TableRow,
)

SECTION_START = re.compile(
    r"^(\d+[A-Z]?)\.(?=\s|[A-Z(])")   # "192. " and glued "192.Whoever"
# "CHAPTER I", glued "CHAPTERI"
CHAPTER_OR_PART = re.compile(r"^(CHAPTER|PART)\s?([IVXLC]+)\b")
# "PRELIMINARY"
CAPS_TITLE = re.compile(r"^[A-Z][A-Z ,.'&\-—()]+$")
ILLUSTRATION = re.compile(r"^Illustrations?\.$")
CENTRED_X = 190          # a line starting right of this is centred
HEADING_MIN_X = 150      # long centred headings start at 151-189; body lines at 118-166
TITLE_TOLERANCE = 6      # side titles sit up to 5 pt off their section's first line
WORD = re.compile(r"[A-Za-z][A-Za-z-]*")


def build_vocabulary(texts: Iterable[str]) -> Counter[str]:
    """Count every word in the Act, so hyphen repair can ask the Act itself."""
    vocab: Counter[str] = Counter()
    for text in texts:
        vocab.update(w.lower() for w in WORD.findall(text))
    return vocab


def join_lines(left: str, right: str, vocab: Counter[str]) -> str:
    """Join two lines. A line ending in '-' is a word broken across lines:
    'imprison-' + 'ment' -> 'imprisonment' (the Act uses that word),
    'property-' + 'mark' -> 'property-mark' (it never uses 'propertymark')."""
    if not left:
        return right
    if left.endswith("-") and right[:1].islower():
        head = WORD.findall(left)[-1].rstrip("-") if WORD.findall(left) else ""
        tail = WORD.findall(right)[0] if WORD.findall(right) else ""
        if vocab[(head + tail).lower()] and not vocab[f"{head}-{tail}".lower()]:
            return left[:-1] + right
        return left + right
    return f"{left} {right}"


def repair_cell(cell: str, vocab: Counter[str]) -> str:
    """Table cells were joined with spaces: 'imprison- ment' -> 'imprisonment',
    'non- cognizable' -> 'non-cognizable'."""
    def fix(match: re.Match[str]) -> str:
        return join_lines(match.group(1) + "-", match.group(2), vocab)
    return re.sub(r"(\S+)- ([a-z]\S*)", fix, cell)


def is_subheading(line: Element, next_text: str) -> bool:
    """A centred line that introduces the next section ("Of hurt", "A.—Summons").
    Long headings start as far left as x=151, but body lines that end a
    section start at 166 in lower case ("used for any religious purpose."),
    so left of 190 a heading must start with a capital letter."""
    text = line.text
    centred = line.x0 >= CENTRED_X or (
        line.x0 >= HEADING_MIN_X and text[:1].isupper())
    return (centred and not text.startswith("(")
            and not ILLUSTRATION.match(text) and not CAPS_TITLE.match(text)
            and bool(SECTION_START.match(next_text) or CHAPTER_OR_PART.match(next_text)))


def stitch_act(act: str, elements: list[Element], vocab: Counter[str]) -> list[Block]:
    """Turn one Act's parsed lines (all pages, cleaned) into Blocks."""
    lines = sorted((e for e in elements if e.text != str(e.page_num)),   # running page numbers
                   key=lambda e: (e.page_num, e.top, e.x0))
    law = [e for e in lines if e.kind == ElementKind.LAW_LINE]
    margin = [e for e in lines if e.kind in (
        ElementKind.SIDE_TITLE, ElementKind.CITATION)]

    blocks: list[dict] = []
    # page -> [(top, block index)]
    start_of: dict[int, list[tuple[float, int]]] = {}

    def open_block(kind: BlockKind, line: Element, number: str | None = None,
                   title: str = "", text: str = "") -> None:
        blocks.append({"act": act, "kind": kind, "number": number, "title": title,
                       "text": text, "start_page": line.page_num,
                       "end_page": line.page_num, "citations": []})

    for i, line in enumerate(law):
        text = line.text
        next_text = law[i + 1].text if i + 1 < len(law) else ""
        current = blocks[-1] if blocks else None
        if (match := SECTION_START.match(text)):
            open_block(BlockKind.SECTION, line,
                       number=match.group(1), text=text)
            start_of.setdefault(line.page_num, []).append(
                (line.top, len(blocks) - 1))
        elif (match := CHAPTER_OR_PART.match(text)):
            kind = BlockKind.PART if match.group(
                1) == "PART" else BlockKind.CHAPTER
            open_block(kind, line, number=match.group(2))
        elif (current and current["kind"] in (BlockKind.PART, BlockKind.CHAPTER)
              and CAPS_TITLE.match(text)):
            current["title"] = f"{current['title']} {text}".strip()
        elif is_subheading(line, next_text):
            open_block(BlockKind.SUBHEADING, line, title=text)
        elif current is None:
            open_block(BlockKind.PREAMBLE, line, text=text)
        else:
            current["text"] = join_lines(current["text"], text, vocab)
            current["end_page"] = line.page_num

    # Margin notes belong to the section that starts on or just below their line;
    # above a page's first section start they belong to the section running on.
    running = None
    for page in sorted({e.page_num for e in margin} | set(start_of)):
        starts = start_of.get(page, [])
        for note in (e for e in margin if e.page_num == page):
            above = [idx for top, idx in starts if top <=
                     note.top + TITLE_TOLERANCE]
            idx = above[-1] if above else running
            if idx is None:
                continue
            if note.kind == ElementKind.CITATION:
                blocks[idx]["citations"].append(note.text)
            else:
                blocks[idx]["title"] = join_lines(
                    blocks[idx]["title"], note.text, vocab)
        if starts:
            running = starts[-1][1]

    return [Block(**b) for b in blocks]


def stitch_rows(rows: list[TableRow], vocab: Counter[str]) -> list[TableRow]:
    """Give page-start rows the section number from the row before them, and
    repair words broken across lines inside cells."""
    out: list[TableRow] = []
    for row in rows:
        cells = [repair_cell(c, vocab) for c in row.cells]
        if row.is_continuation and out and out[-1].schedule == row.schedule:
            cells[0] = out[-1].cells[0]
        out.append(row.model_copy(
            update={"cells": cells, "is_continuation": False}))
    return out
