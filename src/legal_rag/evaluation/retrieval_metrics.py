"""Scoring retrieval against golden questions (Steps 10a, 10d).

What: load a golden file, turn a ranked list of chunks into a ranked list of
      sections, and compute Recall@1/5/10 and MRR.
Rules: several chunks of one section count once; a schedule table row counts
       as the sections it describes (refers_to).
"""
import json
from pathlib import Path

KS = (1, 5, 10)


def load_goldens(path: Path) -> list[dict]:
    """Each golden gains 'expected': {'BNS-322'} and 'set': the file's name."""
    goldens = json.loads(path.read_text(encoding="utf-8"))
    for g in goldens:
        g["expected"] = {f"{g['act_code']}-{s.split()[-1]}" for s in g["expected_section_numbers"]}
        g["set"] = path.stem
    return goldens


def ranked_sections(hits: list[tuple[str | None, list[str]]], limit: int = 10) -> list[set[str]]:
    """(section_id, refers_to) pairs best-first -> section groups best-first."""
    ranks: list[set[str]] = []
    seen: set[str] = set()
    for section_id, refers_to in hits:
        ids = {section_id, *refers_to} - {None}
        if ids - seen:
            ranks.append(ids)
            seen |= ids
        if len(ranks) == limit:
            break
    return ranks


def first_hit(expected: set[str], ranks: list[set[str]]) -> int | None:
    """Rank (1-based) of the first group holding an expected section."""
    return next((r for r, ids in enumerate(ranks, 1) if ids & expected), None)


def score(goldens: list[dict], rankings: list[list[set[str]]]) -> dict:
    """Recall@k and MRR@10 over the questions given."""
    if not goldens:
        return {"n": 0}
    firsts = [first_hit(g["expected"], r) for g, r in zip(goldens, rankings, strict=True)]
    out = {f"R@{k}": round(sum(1 for h in firsts if h and h <= k) / len(firsts), 3) for k in KS}
    out["MRR"] = round(sum(1 / h for h in firsts if h) / len(firsts), 3)
    out["n"] = len(firsts)
    return out
