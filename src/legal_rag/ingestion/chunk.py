"""Chunk (Step 8): cut sections and table rows into searchable pieces.

What: structure-aware recursive chunking. A section that fits the size limit
      is one chunk; a longer one is cut at its own structure — sub-sections (1),
      then Explanation / Illustration / Exception / proviso, then clauses (a) (i),
      then sentences — and small pieces are packed back up to the limit. Every
      table row is one chunk, written as "column: value" pairs. Each chunk
      carries metadata: Act, part, chapter, sub-heading, section, sub-sections,
      and for table rows the sections they describe.
Why: legal meaning lives inside section boundaries, so we never cut a section
     by a fixed window (D2). Measured: 898 of 1,103 sections fit in one chunk.
Fails: never; text that cannot be cut further is kept whole.
"""
import re

from legal_rag.ingestion.parse_models import Chunk, ChunkKind, Section, TableRow

# ~350 tokens: leaves room for header + question in a 512-token reranker
MAX_WORDS = 250
STEM_MAX_WORDS = 60   # a lead-in longer than this is not repeated on every piece

# a real list item, not "sub-section (1)"
_AFTER = r"(?:(?<=[.:;—–-]\s)|(?<=; or )|(?<=; and ))"
SPLIT_LEVELS = [
    # (1) sub-section
    re.compile(_AFTER + r"(?=\(\d+[A-Z]?\)\s)"),
    re.compile(r"(?<=\s)(?=(?:Illustrations?\.|Exception(?: \d+)?\.?\s?[—–-]"
               r"|Explanation(?: \d+)?\.?\s?[—–-]|Provided (?:further )?that))"),
    # (a) clause, (i)
    re.compile(_AFTER + r"(?=\((?:[a-z]{1,2}|[ivx]+)\)\s)"),
    # sentence
    re.compile(r"(?<=[.;:])\s+(?=[A-Z(])"),
    # last resort
    re.compile(r"(?<=[;,])\s+"),
]
LEAD_IN = re.compile(r"[—–:-]\s*$")             # "Whoever—", "namely:—"
NUMBER_ONLY = re.compile(r"^\d+[A-Z]?\.$")       # "35." left alone by a split

# Sub-section metadata. Only a section that starts "N. (1)" has sub-sections
# (440 sections); "(1)" lists inside a clause (BNS 4, 30, ...) are not.
HAS_SUBSECTIONS = re.compile(r"^\d+[A-Z]?\.\s?\(1\)\s")
SUBSECTION = re.compile(
    r"(?:^|(?<=[.:;—–-]\s)|(?<=; or )|(?<=; and ))\((\d+[A-Z]?)\)\s")
STARTS_WITH_SUBSECTION = re.compile(r"^(?:\d+[A-Z]?\.\s?)?\(\d+[A-Z]?\)\s")

# A table row that only states a condition ("If not committed.") needs the
# offence from the first row of its section to make sense on its own.
CONDITION_ONLY = re.compile(
    r"^(?:If |Where |When |In (?:a|any) case|Second or subsequent|\()")
# "126(2), 127(2)" -> 126, 127
SECTION_NUMBERS = re.compile(r"(\d+[A-Z]?)(?:\([^)]*\))*")
DPDP_SECTION = re.compile(r"section (\d+)")

# Column names for each table, used to write a row as "column: value".
TABLE_COLUMNS: dict[str, list[str]] = {
    "FIRST": ["Section", "Offence", "Punishment", "Cognizable or non-cognizable",
              "Bailable or non-bailable", "Triable by"],
    "FIRST-II": ["Offence", "Cognizable or non-cognizable", "Bailable or non-bailable",
                 "Triable by"],
    "359(1)": ["Offence", "BNS section", "Person by whom it may be compounded"],
    "359(2)": ["Offence", "BNS section", "Person by whom it may be compounded"],
    "THE": ["Sl. No.", "Breach", "Penalty"],
}
TABLE_TITLES: dict[tuple[str, str], str] = {
    ("BNSS", "FIRST"): "BNSS > First Schedule > Classification of offences under the "
                       "Bharatiya Nyaya Sanhita",
    ("BNSS", "FIRST-II"): "BNSS > First Schedule > Classification of offences against other laws",
    ("BNSS", "359(1)"): "BNSS > Section 359(1) > Offences compoundable without the Court's permission",
    ("BNSS", "359(2)"): "BNSS > Section 359(2) > Offences compoundable with the Court's permission",
    ("DPDP", "THE"): "DPDP > Schedule > Penalties",
}


def words(text: str) -> int:
    return len(text.split())


def pack(pieces: list[str], limit: int) -> list[str]:
    """Join neighbouring pieces while they fit. A bare section number
    ("35.") always joins the piece after it."""
    out: list[str] = []
    for piece in pieces:
        if out and (NUMBER_ONLY.match(out[-1]) or words(out[-1]) + words(piece) <= limit):
            out[-1] = f"{out[-1]} {piece}"
        else:
            out.append(piece)
    return out


def split_text(text: str, limit: int = MAX_WORDS, level: int = 0) -> list[str]:
    """Cut text at the strongest structure that makes it fit. When the first
    piece is a short lead-in ("Whoever—"), it is repeated at the start of every
    later piece, so "(b) ..." never loses the words that explain it."""
    if words(text) <= limit or level == len(SPLIT_LEVELS):
        return [text]
    parts = [p.strip() for p in SPLIT_LEVELS[level].split(text) if p.strip()]
    if len(parts) == 1:
        return split_text(text, limit, level + 1)
    stem = parts[0] if LEAD_IN.search(parts[0]) and words(
        parts[0]) <= STEM_MAX_WORDS else None
    if stem:
        parts = parts[1:]
        limit -= words(stem)
    pieces: list[str] = []
    for part in parts:
        pieces += split_text(part, limit, level +
                             1) if words(part) > limit else [part]
    chunks = pack(pieces, limit)
    return [f"{stem} … {c}" for c in chunks] if stem else chunks


def subsections_per_piece(section_text: str, pieces: list[str]) -> list[list[str]]:
    """Which sub-sections each piece covers, e.g. [["(1)"], ["(1)", "(2)"]].
    A piece that starts in the middle of a sub-section inherits the one
    running from the piece before it."""
    if not HAS_SUBSECTIONS.match(section_text):
        return [[] for _ in pieces]
    result: list[list[str]] = []
    running: str | None = None
    for piece in pieces:
        found = [f"({n})" for n in SUBSECTION.findall(piece)]
        if running and not STARTS_WITH_SUBSECTION.match(piece):
            found = [running, *found]
        # drop repeats, keep order
        found = list(dict.fromkeys(found))
        result.append(found)
        if found:
            running = found[-1]
    return result


def section_header(section: Section) -> str:
    return f"{section.path}: {section.title}"


def chunk_sections(sections: list[Section]) -> list[Chunk]:
    chunks: list[Chunk] = []
    for section in sections:
        section_id = f"{section.act}-{section.number}"
        pieces = split_text(section.text)
        subsections = subsections_per_piece(section.text, pieces)
        for i, (text, subs) in enumerate(zip(pieces, subsections, strict=True), start=1):
            chunks.append(Chunk(
                id=f"{section_id}-{i}", kind=ChunkKind.SECTION, ordinal=i,
                act=section.act, part=section.part,
                chapter_number=section.chapter_number, chapter_title=section.chapter_title,
                subheading=section.subheading, section_id=section_id,
                section_number=section.number, section_title=section.title,
                subsections=subs, start_page=section.start_page, end_page=section.end_page,
                header=section_header(section), text=text,
            ))
    return chunks


def row_text(row: TableRow) -> str:
    """'Offence: Theft. | Punishment: ... | Triable by: Any Magistrate.'"""
    names = TABLE_COLUMNS[row.schedule]
    return " | ".join(f"{name}: {cell}" for name, cell in zip(names, row.cells, strict=True)
                      if cell)


def row_refers_to(row: TableRow) -> list[str]:
    """The sections a table row describes: the BNS sections in the offences
    and compounding tables, the DPDP sections named in a penalty."""
    if row.schedule == "FIRST":
        numbers = SECTION_NUMBERS.findall(row.cells[0])
        return [f"BNS-{n}" for n in dict.fromkeys(numbers)]
    if row.schedule in ("359(1)", "359(2)"):
        numbers = SECTION_NUMBERS.findall(row.cells[1])
        return [f"BNS-{n}" for n in dict.fromkeys(numbers)]
    if row.act == "DPDP":
        return [f"DPDP-{n}" for n in dict.fromkeys(DPDP_SECTION.findall(row.cells[1]))]
    return []                                         # FIRST-II: other laws, no section


def chunk_rows(rows: list[TableRow]) -> list[Chunk]:
    """One chunk per row. In the BNS offences table a row that only states a
    condition gets the offence of its section's first row in front of it:
    'Theft. … Where value of property is less than 5,000 rupees.'"""
    chunks: list[Chunk] = []
    count: dict[str, int] = {}
    # section number -> first offence
    main_offence: dict[str, str] = {}
    for row in rows:
        count[row.schedule] = count.get(row.schedule, 0) + 1
        n = count[row.schedule]
        cells = list(row.cells)
        if row.schedule == "FIRST":
            if cells[0] not in main_offence:
                main_offence[cells[0]] = cells[1]
            elif CONDITION_ONLY.match(cells[1]):
                cells[1] = f"{main_offence[cells[0]]} … {cells[1]}"
        # a table printed inside a section ("359(1)") belongs to that section
        inside = re.match(r"^\d+[A-Z]?", row.schedule)
        chunks.append(Chunk(
            id=f"{row.act}-{row.schedule}-{n}", kind=ChunkKind.TABLE_ROW, ordinal=n,
            act=row.act, schedule=row.schedule, refers_to=row_refers_to(row),
            section_id=f"{row.act}-{inside.group()}" if inside else None,
            section_number=inside.group() if inside else None,
            start_page=row.page_num, end_page=row.page_num,
            header=TABLE_TITLES[(row.act, row.schedule)],
            text=row_text(row.model_copy(update={"cells": cells})),
        ))
    return chunks
