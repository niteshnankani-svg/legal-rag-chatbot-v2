"""The web API (Step 13): POST /ask and GET /health.

Start: uv run uvicorn legal_rag.api.main:app --port 8000
Docs:  http://localhost:8000/docs  (FastAPI builds a page to try the API)

At start-up (lifespan) the models are loaded once and a small pool of database
connections is opened; each request borrows a connection and gives it back.
Which database: DATABASE_TARGET in .env ("local" or "supabase"), default local.
"""
import os
import threading
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from pgvector.psycopg import register_vector
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field

from legal_rag.chat import ask
from legal_rag.models import load_models
from legal_rag.retrieval.search_law import Retriever, current_run
from legal_rag.storage.db import database_url
from fastapi.middleware.cors import CORSMiddleware
from fastapi import Depends, FastAPI, HTTPException, Request
from legal_rag.api.auth import current_user
import logging
from collections.abc import Iterable
from queue import Queue
from fastapi.sse import EventSourceResponse, ServerSentEvent
state: dict = {}

# Guardrail 5: at most RATE_LIMIT questions per RATE_WINDOW seconds per client.
# Kept in memory: right for one server process; a shared store comes with scaling.
RATE_LIMIT = int(os.environ.get("RATE_LIMIT", "10"))   # .env can raise it for a load test
RATE_WINDOW = 60
_recent: dict[str, deque] = defaultdict(deque)
_rate_lock = threading.Lock()


def allow(client: str) -> bool:
    """True if this client has asked fewer than RATE_LIMIT questions recently."""
    now = time.monotonic()
    with _rate_lock:
        times = _recent[client]
        while times and now - times[0] > RATE_WINDOW:
            times.popleft()
        if len(times) >= RATE_LIMIT:
            return False
        times.append(now)
        return True


def rate_limited_client(http: Request, user: str | None = Depends(current_user)) -> str:
    """Login check (current_user) + rate limit. Runs before any answer starts."""
    client = user or (http.client.host if http.client else "unknown")
    if not allow(client):
        raise HTTPException(
            status_code=429, detail="Too many questions; please wait a minute.")
    return client


def configure(conn) -> None:
    """Run on every new pooled connection: vector type + HNSW setting (D45)."""
    register_vector(conn)
    conn.execute("SET hnsw.ef_search = 100")
    conn.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_dotenv()
    from anthropic import Anthropic

    state["embedder"], state["reranker"] = load_models()
    state["llm"] = Anthropic()
    target = os.environ.get("DATABASE_TARGET", "local")
    state["pool"] = ConnectionPool(database_url(target), min_size=1, max_size=4,
                                   configure=configure, open=True)
    yield
    state["pool"].close()


app = FastAPI(title="Legal RAG v2", version="0.1.0", lifespan=lifespan)

# Which websites may call this API from a browser. Comma-separated in .env;
# later we add the Vercel address here. No cookies are used, so no credentials.
origins = os.environ.get(
    "FRONTEND_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(CORSMiddleware, allow_origins=origins,
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type", "Accept", "Authorization"])


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    # leave out to start a new conversation
    conversation_id: uuid.UUID | None = None


class Source(BaseModel):
    id: str
    title: str
    reason: str                                    # "search" or "cross_ref"


class AskResponse(BaseModel):
    conversation_id: uuid.UUID
    answer: str
    cited: list[str]
    sources: list[Source]
    cache: str | None
    timings_ms: dict[str, int]
    note: str = "Legal information, not legal advice."


def run_ask(request: AskRequest, progress=None) -> AskResponse:
    """The work behind both /ask and /ask/stream."""
    with state["pool"].connection() as conn:
        retriever = Retriever(
            conn, state["embedder"], state["reranker"], state["llm"])
        try:
            result = ask(conn, retriever, request.question,
                         request.conversation_id, state["llm"], progress=progress)
        except KeyError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
    sources = ([Source(id=s.id, title=s.title, reason=s.reason) for s in result.search.all_sections]
               if result.search else [])
    return AskResponse(conversation_id=result.conversation_id, answer=result.answer.text,
                       cited=result.answer.cited, sources=sources, cache=result.cache,
                       timings_ms=result.timings_ms)


@app.post("/ask", response_model=AskResponse, dependencies=[Depends(rate_limited_client)])
def ask_endpoint(request: AskRequest) -> AskResponse:
    return run_ask(request)


@app.get("/health")
def health() -> dict:
    with state["pool"].connection() as conn:
        return {"status": "ok", "data_run": current_run(conn), "models": "loaded"}


@app.post("/ask/stream", response_class=EventSourceResponse,
          dependencies=[Depends(rate_limited_client)])
def ask_stream(request: AskRequest) -> Iterable[ServerSentEvent]:
    """Same answer as /ask, but each finished step is sent first (SSE)."""
    tray: Queue = Queue()

    def work() -> None:
        try:
            answer = run_ask(
                request, progress=lambda step: tray.put(("step", step)))
            tray.put(("answer", answer))
        except HTTPException as error:
            tray.put(("error", error.detail))
        except Exception:
            logging.exception("ask/stream failed")
            tray.put(("error", "Something went wrong. Please try again."))

    threading.Thread(target=work, daemon=True).start()
    while True:
        kind, value = tray.get()
        yield ServerSentEvent(data=value, event=kind)
        if kind != "step":
            return
