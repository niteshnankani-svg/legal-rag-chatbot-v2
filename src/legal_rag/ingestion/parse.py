"""Parse (Step 4): turn a page into labelled Elements.

What: group positioned words into lines, then label each line by region.
Why: a word belongs to the region where it starts (x0), the same rule
     the scan measured, so no word is ever cut in half.
Fails: a Gazette page without a rule line raises; triage should have sent it to REVIEW.
"""
from typing import Any, NamedTuple


class Line(NamedTuple):
    top: float
    x0: float
    text: str


def group_lines(words: list[dict[str, Any]], tolerance: float = 3.0) -> list[Line]:
    """Group positioned words into lines. Words whose tops are within
    `tolerance` points share a line, and are read left to right."""
    groups: list[list[dict[str, Any]]] = []
    for word in sorted(words, key=lambda w: w["top"]):
        if groups and abs(word["top"] - groups[-1][0]["top"]) <= tolerance:
            groups[-1].append(word)
        else:
            groups.append([word])
    lines = []
    for group in groups:
        group.sort(key=lambda w: w["x0"])
        lines.append(
            Line(
                top=min(w["top"] for w in group),
                x0=group[0]["x0"],
                text=" ".join(w["text"] for w in group),
            )
        )
    return lines
