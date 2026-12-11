"""ask(): one question in, one answer out, with memory, caches and a log (Step 12).

Flow for a question in a conversation:
  1. load the last 6 messages of the conversation (short-term memory, D42)
  2. first question only: answer cache (exact question + same data load, D43)
  3. search_law(): rewrite -> search -> rerank -> sections (+ cross-refs)
  4. answer(): Claude writes the answer from those sections; citations checked
  5. save both messages, cache the answer (first questions, valid citations only)
  6. one row in query_logs, with phone and Aadhaar numbers masked (D42)
Used by the API (main.py) and by the end-to-end eval, so both run the same code.
"""
from collections.abc import Callable
import json
import re
import time
import uuid
from typing import Any

import psycopg
from pydantic import BaseModel

from legal_rag.answer.generate import NOTHING_FOUND, Answer, answer, fixed_reply
from legal_rag.retrieval.search_law import (
    Retriever,
    SearchResult,
    current_run,
    question_key,
)

HISTORY = 6
# Guardrail 4: below this best reranker score, say "not found" without calling
# Sonnet. None = off until the eval shows where right and wrong answers separate.
MIN_TOP_SCORE: float | None = None
PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)")
AADHAAR = re.compile(r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)")


class ChatResult(BaseModel):
    conversation_id: uuid.UUID
    answer: Answer
    search: SearchResult | None          # None when the answer came from the cache
    cache: str | None                    # "answer", "search" or None
    timings_ms: dict[str, int]


def mask(text: str) -> str:
    """Hide Aadhaar and phone numbers before anything is logged."""
    return PHONE.sub("[phone]", AADHAAR.sub("[aadhaar]", text))


def start_conversation(conn: psycopg.Connection) -> uuid.UUID:
    conv_id = conn.execute("INSERT INTO conversations DEFAULT VALUES RETURNING id").fetchone()[0]
    conn.commit()
    return conv_id


def recent_messages(conn: psycopg.Connection, conv_id: uuid.UUID, n: int = HISTORY) -> list[dict]:
    """The last n messages, oldest first, as [{"role", "content"}]."""
    rows = conn.execute(
        "SELECT role, content FROM messages WHERE conversation_id = %s ORDER BY id DESC LIMIT %s",
        (conv_id, n)).fetchall()
    return [{"role": r, "content": c} for r, c in reversed(rows)]


def ask(conn: psycopg.Connection, retriever: Retriever, question: str,
        conversation_id: uuid.UUID | None = None, llm: Any = None,
        progress: Callable[[str], None] | None = None) -> ChatResult:
    started = time.perf_counter()
    if conversation_id is None:
        conversation_id = start_conversation(conn)
    elif conn.execute("SELECT 1 FROM conversations WHERE id = %s", (conversation_id,)).fetchone() is None:
        raise KeyError(f"conversation {conversation_id} not found")
    history = recent_messages(conn, conversation_id)
    first = not history
    key, run_id = question_key(question), current_run(conn)

    cached = first and conn.execute(
        "SELECT answer, cited_ids FROM answer_cache WHERE question_key = %s AND run_id = %s "
        "AND created_at > now() - interval '7 days'", (key, run_id)).fetchone()
    if cached:
        result = Answer(text=cached[0], cited=cached[1], invalid_citations=[], model="cache")
        search, cache = None, "answer"
    else:
        search = retriever.search_law(question, history, progress)
        cache = search.cache
        if search.intent != "legal":                                   # guardrail 1
            result = fixed_reply(search.intent)
        elif (MIN_TOP_SCORE is not None and search.top_score is not None
              and search.top_score < MIN_TOP_SCORE):                    # guardrail 4
            result = Answer(text=NOTHING_FOUND, cited=[], invalid_citations=[], model="none")
        else:
            result = answer(question, search.all_sections, history, llm)
            if progress:
                progress("answer")
        if first and result.cited and not result.invalid_citations:
            conn.execute(
                "INSERT INTO answer_cache (question_key, run_id, answer, cited_ids) "
                "VALUES (%s, %s, %s, %s) ON CONFLICT (question_key, run_id) DO NOTHING",
                (key, run_id, result.text, result.cited))

    timings = {**(search.timings_ms if search else {}), "answer": result.ms,
               "total": round((time.perf_counter() - started) * 1000)}
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO messages (conversation_id, role, content, cited_sections) VALUES (%s, %s, %s, %s)",
            [(conversation_id, "user", question, []),
             (conversation_id, "assistant", result.text, result.cited)])
    conn.execute("UPDATE conversations SET last_active_at = now() WHERE id = %s", (conversation_id,))
    conn.execute(
        "INSERT INTO query_logs (conversation_id, question, plan, section_ids, linked_ids, cited_ids, "
        "invalid_cites, cache, timings_ms, input_tokens, output_tokens, error, top_score) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (conversation_id, mask(question),
         json.dumps(search.plan.model_dump(mode="json")) if search and search.plan else None,
         [s.id for s in search.sections] if search else [],
         [s.id for s in search.linked] if search else [],
         result.cited, result.invalid_citations, cache, json.dumps(timings),
         result.input_tokens, result.output_tokens,
         search.fallback_reason if search else None,
         search.top_score if search else None))
    conn.commit()
    return ChatResult(conversation_id=conversation_id, answer=result, search=search,
                      cache=cache, timings_ms=timings)
