"""Run Steps 1-9 on all four Acts: the sections and chunks the database holds.

What: one function, build_all(), used by the loader (scripts/load_db.py) and
      the eval (scripts/eval_embeddings.py), so both see the same chunks.
"""
from pathlib import Path

from legal_rag.ingestion.chunk import chunk_rows, chunk_sections
from legal_rag.ingestion.enrich import enrich
from legal_rag.ingestion.parse_models import Chunk, Section
from legal_rag.ingestion.pipeline import load_act
from legal_rag.ingestion.stitch import build_vocabulary, stitch_act, stitch_rows
from legal_rag.ingestion.tree import build_tree

PDFS = {
    "BNS": Path("data/raw/bns_2023.pdf"),
    "BNSS": Path("data/raw/bnss_2023.pdf"),
    "BSA": Path("data/raw/bsa_2023.pdf"),
    "DPDP": Path("data/raw/dpdp_2023_gazette.pdf"),
}


def build_all(pdfs: dict[str, Path] = PDFS) -> tuple[list[Section], list[Chunk]]:
    """Sections (with cross_refs) and chunks (section pieces + table rows)."""
    sections, rows = [], []
    for act, path in pdfs.items():
        elements, act_rows = load_act(path, act)
        vocab = build_vocabulary([e.text for e in elements])
        sections += build_tree(stitch_act(act, elements, vocab))
        rows += stitch_rows(act_rows, vocab)
    sections = enrich(sections)
    return sections, chunk_sections(sections) + chunk_rows(rows)
