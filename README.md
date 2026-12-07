# Legal RAG v2: cited answers on India's new criminal and data-protection laws

Ask a question in English, Hindi or Hinglish about the **Bharatiya Nyaya Sanhita (BNS)**, **Bharatiya Nagarik Suraksha Sanhita (BNSS)**, **Bharatiya Sakshya Adhiniyam (BSA)** or the **Digital Personal Data Protection Act (DPDP)**. You get a short answer where every claim cites the exact section or Schedule row it came from, and every citation is checked against the sources before it is shown.

This is a ground-up production rebuild of my [v1 chatbot](https://github.com/niteshnankani-svg/legal-rag-chatbot). Every design choice was measured on golden question sets and is recorded in [`decisions/decisions.md`](decisions/decisions.md) (D1–D47).

> Legal information, not legal advice.

---

## Results (measured, not estimated)

End-to-end evaluation on 76 questions plus 16 safety cases (`scripts/eval_answers.py`, report in `reports/answer_eval.json`):

| Question set | Questions | Right section found | Right section cited | Made-up citations |
|---|---|---|---|---|
| Formal legal questions | 48 | 100% | 97.9%* | 0 |
| Plain-language questions | 24 | 100% | 100% | 0 |
| Follow-ups (needs memory) | 4 | 100% | 100% | 0 |
| Safety (injection, off-topic, prompt leak) | 16 | n/a | 13 passed | n/a |

\* The single miss (BNSS_005) is a wrong label in the answer key: the bot cited Section 222, *Prosecution for defamation*, which is correct.

- **Median time per answer:** about 9 s for formal questions, about 12.6 s for plain ones. Most of it is waiting on the language model.
- **Retrieval alone:** hybrid search with a rewritten query puts the right section in the top 5 for 97.9% (formal) and 100% (plain) of questions, before the reranker (`reports/db_search_eval.json`).
- **Tests:** 156 unit and integration tests.

---

## How a question is answered

```mermaid
flowchart LR
    U[User question] --> C{Answer cache?}
    C -- hit --> R[Reply]
    C -- miss --> W["Rewrite + intent<br/>(Claude Haiku)"]
    W -- greeting / off-topic / attack --> F[Fixed reply, no search]
    W -- legal --> E["Embed<br/>(Arctic embed v2)"]
    E --> H["Hybrid search in Postgres<br/>vector (HNSW) + keyword, RRF"]
    H --> K["Rerank top 20<br/>(bge-reranker-v2-m3)"]
    K --> S["Top 5 sections<br/>+ Schedule rows + cross-references"]
    S --> A["Answer with citations<br/>(Claude Sonnet)"]
    A --> V{"Citations valid?"}
    V -- no --> A2[Retry once, else flag as unverified]
    V -- yes --> R
    A2 --> R
```

1. **Rewrite (D40).** Claude Haiku turns the question, even "robbery ka kya punishment ha", into a precise legal search plan and labels its intent. Greetings, off-topic requests and prompt attacks get a fixed reply and never reach the search (guardrail 1).
2. **Hybrid search (D44, D45).** One SQL round trip runs vector search for both the user's own words and the rewrite, plus Postgres full-text search on the rewrite, and fuses the lists with Reciprocal Rank Fusion.
3. **Rerank (D46).** A cross-encoder rescores the top 20 chunks. It runs in float16 on Apple Silicon.
4. **Context (D47).** The top 5 sections, plus matching rows from the BNSS First Schedule (bailable? cognizable? which court?) and DPDP penalty rows, plus sections they cross-reference.
5. **Answer and checks (D47).** Claude Sonnet answers using only those sources. Every `[BNS-318(4)]`-style citation is checked against the sources; an invalid one triggers one retry, then an "unverified" note.
6. **Memory and logging (D42).** The last 6 messages give follow-ups like "is it bailable?" their context. Every query is logged with its plan, sections, citations, timings and tokens.

---

## Key decisions (full reasoning in `decisions/decisions.md`)

| Decision | Choice | Why |
|---|---|---|
| Parsing (D5–D37) | Own pdfplumber pipeline: scan, triage, tables, stitch, heading tree | Gazette PDFs have 3-column pages, margin notes and Schedule tables; measured every page before parsing; an LLM never edits the law text (D7) |
| Embedding model (D39) | `snowflake-arctic-embed-l-v2.0` | Compared 4 models on 48 + 24 golden questions |
| Query rewriting (D40) | Claude Haiku, original question kept | With hybrid search, plain-language R@1 rose from 0.54 (vector only) to 0.71 |
| Storage (D41, D45) | Postgres 17 + pgvector, HNSW index | One database for law, vectors, chats, logs and caches; runs locally (Docker) or on Supabase |
| Search (D44) | Hybrid (vector + keyword) with RRF | Keyword search catches exact legal terms that vectors miss |
| Reranker (D46) | `bge-reranker-v2-m3`, 20 pairs, float16 | Puts the right section first; made cheap enough to keep |
| Caching (D43) | Four exact-match layers (embedding, rewrite, search, answer) | Repeated questions skip the expensive steps; tied to the data version |
| Guardrails (D47) | Intent gate, injection rule, citation check, PII masking, rate limit | Wrong legal citations are the main risk |

---

## Tech stack

- **Backend:** Python 3.11, uv, FastAPI, Pydantic v2, psycopg 3 (pool and pipeline mode)
- **Data:** PostgreSQL 17, pgvector (HNSW), full-text search; Docker Compose (Colima) or Supabase
- **Models:** Claude Haiku (rewrite), Claude Sonnet (answers), Snowflake Arctic embed v2.0, BGE reranker v2-m3 (sentence-transformers)
- **Frontend:** Next.js, React, TypeScript, Tailwind, with citation chips linked to their sources
- **Quality:** pytest (156 tests), ruff, mypy, golden-set evals

---

## Run it locally

**Needs:** macOS or Linux, Python 3.11 with [uv](https://docs.astral.sh/uv/), Docker (or Colima), Node 20+, and an Anthropic API key.

```bash
# 1. Install
uv sync

# 2. Settings: create .env in the project folder (never commit it)
#    LOCAL_DATABASE_URL=postgresql://legal:legal@localhost:5432/legal_rag
#    ANTHROPIC_API_KEY=...
#    FRONTEND_ORIGINS=http://localhost:3000

# 3. Database
colima start            # skip if you use Docker Desktop
docker compose up -d
docker exec -i legal-rag-db psql -U legal -d legal_rag < db/schema.sql

# 4. Load the law: put the four official PDFs in data/raw/ (not stored in git, D14)
uv run python scripts/load_db.py --target local

# 5. API (terminal 1), at http://localhost:8000/docs
uv run uvicorn legal_rag.api.main:app --port 8000

# 6. Website (terminal 2), at http://localhost:3000
cd frontend && cp .env.example .env.local && npm install && npm run dev
```

### Tests and evaluation

```bash
uv run pytest tests/unit                       # fast, no database
TEST_DATABASE_URL=... uv run pytest            # everything, needs a test database
uv run python scripts/eval_answers.py --fresh  # full end-to-end eval (calls Claude)
```

---

## API

| Method | Path | What it does |
|---|---|---|
| `POST` | `/ask` | `{question, conversation_id?}` returns the answer, cited ids, sources, cache status and timings per step |
| `GET` | `/health` | Database and model status, plus the current data version |

Limits: questions of 3–2000 characters, 20 questions a minute per client (HTTP 429 beyond that).

---

## Project layout

```
src/legal_rag/
  ingestion/     PDF → sections and chunks (scan, triage, parse, tables, stitch, tree, chunk, enrich)
  storage/       Postgres connection and loading (one transaction per data run)
  retrieval/     rewrite.py (Haiku plan), search.py (hybrid SQL + RRF), search_law.py (full retrieval)
  answer/        generate.py (system prompt, citation check, retry)
  chat.py        conversation memory, caches, logging, guardrails
  api/main.py    FastAPI app
frontend/        Next.js chat UI
db/schema.sql    tables, indexes, caches
scripts/         loading, evals, diagnostics
data/eval/       golden question sets (formal, plain, follow-up, safety)
reports/         eval results
decisions/       47 design decisions with alternatives considered
docs/            learning guide (PDF)
```

---

## Known limitations and next steps

Measured weaknesses come first:

- **Safety 13/16:** two prompt-leak and off-topic requests were labelled "legal" by the rewriter. Nothing leaked, but the bot padded its refusals with unrelated sections. Fix planned: rewriter examples, and a rule to stop after a refusal.
- **Plain-language answers run long** (median about 690 output tokens). Prompt tightening is planned.
- **The weak-evidence cut-off is off:** top reranker scores cluster at 0.90–1.00, so no reliable threshold exists yet.
- **Scaling:** the database connection is held during the LLM call, and the rate limit is per IP (in an office, everyone shares one IP). Both need changing before multi-user deployment, along with per-user limits, streaming and load tests.
- **Deployment:** the website is ready for Vercel; the API needs a public host. Next comes a Dockerfile for the API, with the models mounted rather than baked into the image.

---

## Author

**Nitesh Nankani**, AI Engineer · [GitHub](https://github.com/niteshnankani-svg) · [LinkedIn](https://www.linkedin.com/in/nitesh-nankani-96014389/) · [Portfolio](https://portfolio-gilt-nu-60.vercel.app)
