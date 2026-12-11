"""search_law(): from a user's question to the sections an answer is written from (Step 11).

Steps (D40, D44, D46):
  1. caches      first questions only: search_cache (whole result), rewrite_cache (plan)
  2. rewrite     Claude restates the question in the law's words; follow-ups use
                 the recent turns. On failure: fallback path (vector search only)
  3. embed       Arctic vectors for the user's words + the rewrite
  4. search      hybrid: vector for every text, keyword for the rewrite, RRF
  5. rerank      bge-reranker reads the top 20 chunks against the legal query
  6. sections    chunks -> the 5 best sections (full text from the sections table)
  7. cross-refs  one hop from the top 2 sections, at most 3 more (Step 9)
  +  schedule rows  table rows found among the reranked chunks (e.g. the BNSS
                 First Schedule row saying cheating is "Bailable") are kept as
                 their own sources, at most 3: a section's text does not say
                 whether its offence is bailable, the row does.
The models and the database connection are passed in, so tests use fakes and
the app loads the models only once.
"""
from collections.abc import Callable
import json
import re
import time
from typing import Any, Literal

import psycopg
from pydantic import BaseModel, ConfigDict

from legal_rag.retrieval.rewrite import Intent, SearchPlan, rewrite
from legal_rag.retrieval.search import Hit, hybrid_search, vector_search

TOP_SECTIONS = 5
RERANK_TOP = 20
CROSS_REF_FROM = 2          # follow links only from the best 2 sections
MAX_LINKED = 3
MAX_ROWS = 3                # schedule table rows given to the answer step


class FoundSection(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str                                  # "BNS-318"
    act: str
    number: str
    title: str
    text: str
    score: float | None = None               # reranker score; None for linked sections
    reason: Literal["search", "cross_ref", "schedule"] = "search"
    linked_from: str | None = None           # "BNS-319" for a cross_ref


class SearchResult(BaseModel):
    question: str
    plan: SearchPlan | None                  # None: rewrite failed or skipped -> fallback
    sections: list[FoundSection]             # best first
    linked: list[FoundSection]               # cross-referenced, one hop
    rows: list[FoundSection] = []            # schedule table rows (reason="schedule")
    run_id: int
    cache: Literal["search"] | None = None
    fallback_reason: str | None = None
    intent: Intent = "legal"                 # guardrail 1: anything else is not searched
    top_score: float | None = None           # best reranker score (guardrail 4)
    timings_ms: dict[str, int] = {}

    @property
    def all_sections(self) -> list[FoundSection]:
        return [*self.sections, *self.rows, *self.linked]


def question_key(question: str) -> str:
    """Normalised form for exact-match caching: lower case, letters/digits only."""
    return " ".join(re.findall(r"[a-z0-9ऀ-ॿ]+", question.lower()))


def current_run(conn: psycopg.Connection) -> int:
    row = conn.execute("SELECT id FROM ingest_runs ORDER BY id DESC LIMIT 1").fetchone()
    if row is None:
        raise RuntimeError("the database holds no data: run scripts/load_db.py first")
    return row[0]


def fetch_sections(conn: psycopg.Connection, ids: list[str]) -> dict[str, dict]:
    rows = conn.execute(
        "SELECT id, act, number, title, text, cross_refs FROM sections WHERE id = ANY(%s)",
        (ids,),
    ).fetchall()
    keys = ("id", "act", "number", "title", "text", "cross_refs")
    return {row[0]: dict(zip(keys, row, strict=True)) for row in rows}


def fetch_rows(conn: psycopg.Connection, ids: list[str]) -> dict[str, FoundSection]:
    """Schedule table rows by chunk id, as sources the answer step can cite."""
    rows = conn.execute("SELECT id, act, header, text FROM chunks WHERE id = ANY(%s)",
                        (ids,)).fetchall()
    return {cid: FoundSection(id=cid, act=act, number="", title=header, text=text,
                              reason="schedule") for cid, act, header, text in rows}


def best_sections(hits: list[Hit], scores: list[float], limit: int = TOP_SECTIONS) -> list[tuple[str, float]]:
    """Chunks best-first -> sections best-first, each with its best chunk's score.
    A table row stands for the sections it describes (refers_to)."""
    chosen: dict[str, float] = {}
    for hit, score in zip(hits, scores, strict=True):
        for section_id in [hit.section_id, *hit.refers_to]:
            if section_id and section_id not in chosen:
                chosen[section_id] = score
        if len(chosen) >= limit:
            break
    return list(chosen.items())[:limit]


class Retriever:
    def __init__(self, conn: psycopg.Connection, embedder: Any, reranker: Any,
                 llm: Any = None, rewrite_timeout: float = 10.0) -> None:
        self.conn = conn
        self.embedder = embedder         # has encode_query(list[str]) -> vectors
        self.reranker = reranker         # has predict(list[(query, text)]) -> scores
        self.llm = llm                   # anthropic.Anthropic(); None = make one
        self.rewrite_timeout = rewrite_timeout

    def search_law(self, question: str, history: list[dict] | None = None,
                   progress: Callable[[str], None] | None = None) -> SearchResult:
        history = history or []
        first = not history                     # follow-ups depend on the conversation
        key = question_key(question)
        times: dict[str, int] = {}
        clock = time.perf_counter()

        def lap(name: str) -> None:
            nonlocal clock
            now = time.perf_counter()
            times[name] = round((now - clock) * 1000)
            clock = now
            if progress:                  # ring the bell: this step just finished
                progress(name)

        run_id = current_run(self.conn)
        plan, fallback = self._plan(question, history, key, first)
        lap("rewrite")
        if plan and plan.intent != "legal":          # greeting / out of scope / attack
            return SearchResult(question=question, plan=plan, sections=[], linked=[],
                                run_id=run_id, intent=plan.intent, timings_ms=times)

        if first and (cached := self._cached_search(key, run_id)):
            sections, rows, linked = cached
            lap("cache")
            top = max((s.score for s in [*sections, *rows] if s.score is not None), default=None)
            return SearchResult(question=question, plan=plan, sections=sections, rows=rows,
                                linked=linked, run_id=run_id, cache="search", top_score=top,
                                timings_ms=times)

        texts = [question, *plan.queries] if plan else [question]
        vectors = list(self.embedder.encode_query(texts))
        lap("embed")

        hits = (hybrid_search(self.conn, vectors, plan.queries) if plan
                else vector_search(self.conn, vectors[0]))
        lap("search")

        top = hits[:RERANK_TOP]
        rerank_text = plan.legal_query if plan else question
        scores = [float(s) for s in self.reranker.predict(
            [(rerank_text, f"{h.header}\n{h.text}") for h in top])] if top else []
        order = sorted(range(len(top)), key=lambda i: -scores[i])
        ranked = best_sections([top[i] for i in order], [scores[i] for i in order])
        rows = [FoundSection(id=top[i].chunk_id, act=top[i].chunk_id.split("-")[0], number="",
                             title=top[i].header, text=top[i].text, score=scores[i],
                             reason="schedule")
                for i in order if top[i].refers_to][:MAX_ROWS]
        lap("rerank")

        sections, linked = self._load(ranked)
        lap("sections")

        if first:
            self._store_search(key, run_id, [*sections, *rows], linked)
        return SearchResult(question=question, plan=plan, sections=sections, rows=rows,
                            linked=linked, run_id=run_id, fallback_reason=fallback,
                            top_score=max(scores) if scores else None, timings_ms=times)

    # -- steps ---------------------------------------------------------------

    def _plan(self, question: str, history: list[dict], key: str,
              first: bool) -> tuple[SearchPlan | None, str | None]:
        """Rewrite cache, else Claude; on any failure the fallback path (no plan)."""
        if first:
            row = self.conn.execute("SELECT plan FROM rewrite_cache WHERE question_key = %s",
                                    (key,)).fetchone()
            if row:
                return SearchPlan.model_validate(row[0]), None
        try:
            plan = rewrite(question, self.llm, history, self.rewrite_timeout)
        except Exception as error:  # noqa: BLE001 - any failure: search with the user's words
            return None, f"{type(error).__name__}: {str(error)[:200]}"
        if first:
            self.conn.execute(
                "INSERT INTO rewrite_cache (question_key, plan) VALUES (%s, %s) "
                "ON CONFLICT (question_key) DO NOTHING",
                (key, json.dumps(plan.model_dump(mode="json"))))
            self.conn.commit()
        return plan, None

    def _load(self, ranked: list[tuple[str, float]]) -> tuple[list[FoundSection], list[FoundSection]]:
        """Full text of the chosen sections, plus one hop of their cross-references."""
        rows = fetch_sections(self.conn, [sid for sid, _ in ranked])
        sections = [FoundSection(**{k: v for k, v in rows[sid].items() if k != "cross_refs"},
                                 score=score)
                    for sid, score in ranked if sid in rows]
        wanted: list[tuple[str, str]] = []                     # (linked id, from id)
        have = {s.id for s in sections}
        for s in sections[:CROSS_REF_FROM]:
            for ref in rows[s.id]["cross_refs"]:
                if ref not in have and len(wanted) < MAX_LINKED:
                    wanted.append((ref, s.id))
                    have.add(ref)
        linked_rows = fetch_sections(self.conn, [ref for ref, _ in wanted])
        linked = [FoundSection(**{k: v for k, v in linked_rows[ref].items() if k != "cross_refs"},
                               reason="cross_ref", linked_from=src)
                  for ref, src in wanted if ref in linked_rows]
        return sections, linked

    def _cached_search(self, key: str, run_id: int) -> tuple[list[FoundSection], list[FoundSection], list[FoundSection]] | None:
        row = self.conn.execute(
            "SELECT section_ids, scores, linked_ids FROM search_cache "
            "WHERE question_key = %s AND run_id = %s AND created_at > now() - interval '7 days'",
            (key, run_id)).fetchone()
        if row is None:
            return None
        ids, scores, linked_ids = row                # ids: sections, then schedule rows
        found = fetch_sections(self.conn, [*ids, *linked_ids])
        table_rows = fetch_rows(self.conn, [i for i in ids if i not in found])
        sections = [FoundSection(**{k: v for k, v in found[i].items() if k != "cross_refs"},
                                 score=sc) for i, sc in zip(ids, scores, strict=True) if i in found]
        rows = [table_rows[i].model_copy(update={"score": sc})
                for i, sc in zip(ids, scores, strict=True) if i in table_rows]
        linked = [FoundSection(**{k: v for k, v in found[i].items() if k != "cross_refs"},
                               reason="cross_ref") for i in linked_ids if i in found]
        return sections, rows, linked

    def _store_search(self, key: str, run_id: int, sections: list[FoundSection],
                      linked: list[FoundSection]) -> None:
        self.conn.execute(
            "INSERT INTO search_cache (question_key, run_id, section_ids, scores, linked_ids) "
            "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (question_key, run_id) DO UPDATE SET "
            "section_ids = EXCLUDED.section_ids, scores = EXCLUDED.scores, "
            "linked_ids = EXCLUDED.linked_ids, created_at = now()",
            (key, run_id, [s.id for s in sections], [s.score or 0.0 for s in sections],
             [s.id for s in linked]))
        self.conn.commit()
