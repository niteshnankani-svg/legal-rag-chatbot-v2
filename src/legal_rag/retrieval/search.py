"""Search inside Postgres (Step 10d): vector, keyword and hybrid.

What: three ways to find chunks for a question, all in SQL.
  vector_search   cosine distance with pgvector: ORDER BY embedding <=> question
  keyword_search  Postgres full-text search, any word may match (like BM25)
  hybrid_search   both, for one or more query texts (own words + rewrite),
                  merged with Reciprocal Rank Fusion
Why RRF: cosine distances and keyword scores are on different scales and cannot
     be added. RRF only uses each list's ranks: a chunk scores 1/(60 + rank) in
     every list it appears in, and the sums decide the order.
This is the core of search_law(), the tool a v3 agent will call (D42).
"""
from typing import NamedTuple

import numpy as np
import psycopg

RRF_K = 60          # the usual constant: dampens the gap between rank 1 and rank 2
POOL = 50           # chunks taken from each list before fusing


class Hit(NamedTuple):
    chunk_id: str
    section_id: str | None
    refers_to: list[str]
    header: str
    text: str
    score: float


COLUMNS = "id, section_id, refers_to, header, text"

VECTOR_SQL = f"""
SELECT {COLUMNS}, 1 - (embedding <=> %(vector)s) AS score
FROM chunks ORDER BY embedding <=> %(vector)s LIMIT %(limit)s
"""

# to_tsvector stems the question and drops stop words; joining the remaining
# words with | means ANY word may match (plain websearch_to_tsquery needs ALL
# words, which a long question never satisfies). 'simple' keeps the stems as is.
# ts_rank, not ts_rank_cd: _cd rewards words standing close together, which an
# any-word query rarely gives. Measured on the 72 goldens, R@10 formal / plain:
# ts_rank_cd 0.667 / 0.25, ts_rank 0.938 / 0.417 (BM25 in Python: 0.896 / 0.458).
KEYWORD_SQL = f"""
WITH q AS (
    SELECT to_tsquery('simple', array_to_string(
               tsvector_to_array(to_tsvector('english', %(text)s)), ' | ')) AS query
)
SELECT {COLUMNS}, ts_rank(search_words, q.query) AS score
FROM chunks, q
WHERE q.query <> ''::tsquery AND search_words @@ q.query
ORDER BY score DESC LIMIT %(limit)s
"""


def vector_search(conn: psycopg.Connection, vector: np.ndarray, limit: int = POOL) -> list[Hit]:
    rows = conn.execute(
        VECTOR_SQL, {"vector": vector, "limit": limit}).fetchall()
    return [Hit(*row) for row in rows]


def keyword_search(conn: psycopg.Connection, text: str, limit: int = POOL) -> list[Hit]:
    rows = conn.execute(KEYWORD_SQL, {"text": text, "limit": limit}).fetchall()
    return [Hit(*row) for row in rows]


def rrf(lists: list[list[Hit]], k: int = RRF_K) -> list[Hit]:
    """Merge ranked lists: each chunk gets the sum of 1/(k + rank) over the
    lists it appears in. Returns hits best-first, score = the fused score."""
    scores: dict[str, float] = {}
    first_seen: dict[str, Hit] = {}
    for hits in lists:
        for rank, hit in enumerate(hits, 1):
            scores[hit.chunk_id] = scores.get(
                hit.chunk_id, 0.0) + 1 / (k + rank)
            first_seen.setdefault(hit.chunk_id, hit)
    order = sorted(scores, key=scores.get, reverse=True)
    return [first_seen[c]._replace(score=scores[c]) for c in order]


def hybrid_search(conn: psycopg.Connection, vectors: list[np.ndarray],
                  keyword_texts: list[str], limit: int = POOL) -> list[Hit]:
    """Vector lists for every query vector (own words + rewrite); keyword
    lists only for keyword_texts (the rewrite: keyword search needs the law's
    words). All lists are fused by RRF.
    Pipeline mode sends every query before waiting for any answer: one trip
    over the network instead of one per query (Supabase: ~340 ms per trip)."""
    with conn.pipeline():
        cursors = [conn.execute(
            VECTOR_SQL, {"vector": v, "limit": limit}) for v in vectors]
        cursors += [conn.execute(KEYWORD_SQL,
                                 {"text": t, "limit": limit}) for t in keyword_texts]
    lists = [[Hit(*row) for row in cur.fetchall()] for cur in cursors]
    return rrf(lists)
