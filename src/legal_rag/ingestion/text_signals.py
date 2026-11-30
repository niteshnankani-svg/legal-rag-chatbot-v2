"""Text-only signals for the page scan. No PDF needed, so fully unit-testable.

What: turn a page's extracted text into numbers and markers.
Why: triage needs cheap, deterministic signals, no LLM.
Fails: never raises on odd text; empty input returns zero values.
"""

import re


from legal_rag.ingestion.scan_models import Marker, PageRole
SCHEDULE_HEADING = re.compile(
    r"^\s*THE\s+(?:([A-Z]+)\s+)?SCHEDULE\b", flags=re.MULTILINE)


def _longest_letter_run(word: str) -> int:
    """Length of the longest run of letters in a word ('the....day' -> 3)."""
    runs = re.findall(r"[A-Za-z]+", word)
    return max((len(run) for run in runs), default=0)


def long_token_ratio(words: list[str], max_len: int = 25) -> float:
    """Share of words containing more than max_len letters in a row
    (a sign of missing spaces). Dots, underscores and punctuation break
    a run, so form blanks and decoration lines don't count.
    Empty list returns 0.0."""
    if not words:
        return 0.0
    long_count = sum(1 for w in words if _longest_letter_run(w) > max_len)
    return long_count / len(words)


def garbled_count(text: str) -> int:
    """Count broken glyphs: each '(cid:<number>)' and each '\ufffd' counts 1."""
    cid_count = len(re.findall(r"\(cid:\d+\)", text))
    replacement_count = text.count("\ufffd")
    return cid_count + replacement_count
    """Count broken glyphs: each '(cid:<number>)' and each '\ufffd' counts 1."""


def count_section_starts(text: str) -> int:
    """Count lines that START with a section number like '122.' or '43A.'
    followed by a space. Known limitation: misses Gazette lines where a
    side title comes first ('Voluntarily 122. ...')."""
    pattern = r"^\s*\d{1,3}[A-Z]?\.\s"
    return len(re.findall(pattern, text, flags=re.MULTILINE))


def page_markers(text: str) -> list[Marker]:
    """Return the markers present on this page.
    SCHEDULE_START matches only an uppercase line start like 'THE SCHEDULE'
    or 'THE FIRST SCHEDULE', so 'the First Schedule' in body text does not."""
    markers: list[Marker] = []
    if "LIST OF ABBREVIATIONS" in text:
        markers.append(Marker.ABBREVIATIONS)
    if "ARRANGEMENT OF SECTIONS" in text:
        markers.append(Marker.TOC_START)
    if "be it enacted" in text.lower():
        markers.append(Marker.ENACTMENT)
    if re.search(r"^\s*THE\s+(?:[A-Z]+\s+)?SCHEDULE\b", text, flags=re.MULTILINE):
        markers.append(Marker.SCHEDULE_START)
    if "STATEMENT OF OBJECTS AND REASONS" in text:
        markers.append(Marker.OBJECTS)
    return markers


def assign_roles(markers_per_page: list[list[Marker]]) -> list[PageRole]:
    """Give every page a role by walking the pages in order.
    The role only changes when a marker appears at the right moment;
    otherwise each page keeps the role of the page before it."""
    role = PageRole.FRONT_MATTER
    roles: list[PageRole] = []
    for markers in markers_per_page:
        if Marker.OBJECTS in markers:
            role = PageRole.BACK_MATTER
        elif Marker.TOC_START in markers and role == PageRole.FRONT_MATTER:
            role = PageRole.TOC
        elif Marker.ENACTMENT in markers and role in (
            PageRole.FRONT_MATTER,
            PageRole.TOC,
        ):
            role = PageRole.BODY
        elif Marker.SCHEDULE_START in markers and role == PageRole.BODY:
            role = PageRole.SCHEDULE
        roles.append(role)
    return roles

    SCHEDULE_HEADING = re.compile(
        r"^\s*THE\s+(?:([A-Z]+)\s+)?SCHEDULE\b", flags=re.MULTILINE)


def schedule_heading(text: str) -> str | None:
    """Which schedule heading is on this page: 'FIRST', 'SECOND', ...,
    'THE' for a plain 'THE SCHEDULE', or None if there is none."""
    match = SCHEDULE_HEADING.search(text)
    if match is None:
        return None
    return match.group(1) or "THE"


def assign_schedules(headings: list[str | None], roles: list[PageRole]) -> list[str | None]:
    """Give each schedule page the schedule it belongs to (FIRST, SECOND, THE).
    Pages that aren't schedule pages get None, so a contents line like
    'THE SCHEDULE.' never starts a schedule."""
    current: str | None = None
    result: list[str | None] = []
    for heading, role in zip(headings, roles):
        if role != PageRole.SCHEDULE:
            result.append(None)
            continue
        if heading is not None:
            current = heading
        result.append(current)
    return result
