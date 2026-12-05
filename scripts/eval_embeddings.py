"""Step 10a: compare embedding models, with and without a reranker, on the
golden questions.

What: build all 1,979 chunks from the four Acts, embed them with each model,
      and for each golden question check whether the expected section comes
      back in the top 1 / 5 / 10. Then let the reranker re-order each model's
      top 30 and check again.
Why: public leaderboards do not test Indian statutes; our own questions do.
Run: uv run --group eval python scripts/eval_embeddings.py
     uv run --group eval python scripts/eval_embeddings.py --models bm25 bge-m3
     uv run --group eval python scripts/eval_embeddings.py --goldens data/eval/plain_goldens.json
     ... --rewrite   search with the LLM's SearchPlan (needs ANTHROPIC_API_KEY);
                     rows are named "<model>+rewrite"
     ... --rewrite --keep-original --no-act-filter   the variants measured for D40
Output: a table on screen and reports/embedding_eval.json
        (reports/embedding_eval_<goldens file>.json for another question set).
"""
import argparse
import gc
import json
import os
import re
import time
from pathlib import Path

import numpy as np

from legal_rag.ingestion.chunk import chunk_rows, chunk_sections
from legal_rag.ingestion.enrich import enrich
from legal_rag.ingestion.parse_models import Chunk
from legal_rag.ingestion.pipeline import load_act
from legal_rag.ingestion.stitch import build_vocabulary, stitch_act, stitch_rows
from legal_rag.ingestion.tree import build_tree

PDFS = {
    "BNS": Path("data/raw/bns_2023.pdf"),
    "BNSS": Path("data/raw/bnss_2023.pdf"),
    "BSA": Path("data/raw/bsa_2023.pdf"),
    "DPDP": Path("data/raw/dpdp_2023_gazette.pdf"),
}
GOLDENS = Path("data/eval/retriever_goldens.json")
CACHE = Path("data/eval/cache")
REPORT = Path("reports/embedding_eval.json")

# name -> Hugging Face model id ("bm25" and "openai-3-small" are handled apart)
MODELS = {
    "bm25": None,                                        # keyword baseline, no model
    "bge-m3": "BAAI/bge-m3",
    "qwen3-0.6b": "Qwen/Qwen3-Embedding-0.6B",
    "embeddinggemma-300m": "google/embeddinggemma-300m",  # gated: accept licence on HF first
    "arctic-l-v2": "Snowflake/snowflake-arctic-embed-l-v2.0",
    "openai-3-small": "text-embedding-3-small",          # needs OPENAI_API_KEY
}
RERANKER = "BAAI/bge-reranker-v2-m3"
RERANK_TOP = 30          # chunks the reranker re-orders per question
MAX_TOKENS = 512         # what the reranker reads; chunks are sized for it (D37)
KS = (1, 5, 10)
NAMES_A_SECTION = re.compile(r"\bsections?\s+\d", re.IGNORECASE)   # question gives the number away


def build_chunks() -> list[Chunk]:
    """The same chunks Step 8 makes, for all four Acts."""
    sections, rows = [], []
    for act, path in PDFS.items():
        elements, act_rows = load_act(path, act)
        vocab = build_vocabulary([e.text for e in elements])
        sections += build_tree(stitch_act(act, elements, vocab))
        rows += stitch_rows(act_rows, vocab)
    return chunk_sections(enrich(sections)) + chunk_rows(rows)


def load_goldens(path: Path) -> list[dict]:
    """Each golden gets 'expected': {"BNS-322"} and 'names_section': True/False."""
    goldens = json.loads(path.read_text(encoding="utf-8"))
    for g in goldens:
        g["expected"] = {f"{g['act_code']}-{s.split()[-1]}" for s in g["expected_section_numbers"]}
        g["names_section"] = bool(NAMES_A_SECTION.search(g["question"]))
    return goldens


def points_to(chunk: Chunk) -> set[str]:
    """Sections a chunk stands for: its own section, plus the sections a
    table row describes (a BNSS First Schedule row about BNS-103)."""
    return {chunk.section_id, *chunk.refers_to} - {None}


def ranked_sections(order: list[int], chunks: list[Chunk], limit: int = 10) -> list[set[str]]:
    """Walk chunks best-first; each new section (or group, for a table row)
    takes the next rank. Several chunks of one section count once."""
    ranks: list[set[str]] = []
    seen: set[str] = set()
    for i in order:
        ids = points_to(chunks[i])
        if ids - seen:
            ranks.append(ids)
            seen |= ids
        if len(ranks) == limit:
            break
    return ranks


def score(goldens: list[dict], rankings: list[list[set[str]]]) -> dict:
    """Recall@1/5/10 and MRR@10, overall, per Act, and with/without the
    section number in the question."""
    def metrics(pairs: list[tuple[dict, list[set[str]]]]) -> dict:
        if not pairs:
            return {"n": 0}
        out = {}
        firsts = []
        for g, ranks in pairs:
            hit = next((r for r, ids in enumerate(ranks, 1) if ids & g["expected"]), None)
            firsts.append(hit)
        for k in KS:
            out[f"R@{k}"] = round(sum(1 for h in firsts if h and h <= k) / len(pairs), 3)
        out["MRR"] = round(sum(1 / h for h in firsts if h) / len(pairs), 3)
        out["n"] = len(pairs)
        return out

    pairs = list(zip(goldens, rankings, strict=True))
    result = {"all": metrics(pairs)}
    for act in PDFS:
        result[act] = metrics([p for p in pairs if p[0]["act_code"] == act])
    result["names_section"] = metrics([p for p in pairs if p[0]["names_section"]])
    result["plain"] = metrics([p for p in pairs if not p[0]["names_section"]])
    for style in sorted({g.get("style") for g in goldens} - {None}):   # plain / hinglish
        result[f"style_{style}"] = metrics([p for p in pairs if p[0].get("style") == style])
    return result


def free_memory() -> None:
    """Give a finished model's memory back before the next one loads.
    Without this, models pile up in memory, the Mac swaps to disk, and a
    batch that took 2 seconds takes 4 minutes."""
    gc.collect()
    import torch

    if torch.backends.mps.is_available():
        torch.mps.empty_cache()


def embed_hf(model_id: str, chunks: list[Chunk], questions: list[str], name: str):
    """Chunk and question vectors from a sentence-transformers model. Each
    model's own query/document prompts are used (encode_query/encode_document).
    Chunk vectors are cached, so a second run is fast."""
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(model_id, trust_remote_code=True)
    model.max_seq_length = MAX_TOKENS
    lengths = [len(model.tokenizer(c.embed_text)["input_ids"]) for c in chunks]
    cache = CACHE / f"{name}.npy"
    if cache.exists() and np.load(cache).shape[0] == len(chunks):
        docs = np.load(cache)
    else:
        docs = model.encode_document([c.embed_text for c in chunks], batch_size=8,
                                     normalize_embeddings=True, show_progress_bar=True)
        CACHE.mkdir(parents=True, exist_ok=True)
        np.save(cache, docs)
    queries = model.encode_query(questions, normalize_embeddings=True)
    del model
    free_memory()
    over = sum(n > MAX_TOKENS for n in lengths)
    return docs, queries, {"chunks_over_512_tokens": over, "longest_chunk_tokens": max(lengths)}


def embed_openai(model_id: str, chunks: list[Chunk], questions: list[str], name: str):
    from openai import OpenAI

    client = OpenAI()

    def encode(texts: list[str]) -> np.ndarray:
        vectors = []
        for start in range(0, len(texts), 100):
            reply = client.embeddings.create(model=model_id, input=texts[start:start + 100])
            vectors += [d.embedding for d in reply.data]
        return np.array(vectors)       # OpenAI vectors are already length 1

    cache = CACHE / f"{name}.npy"
    if cache.exists() and np.load(cache).shape[0] == len(chunks):
        docs = np.load(cache)
    else:
        docs = encode([c.embed_text for c in chunks])
        CACHE.mkdir(parents=True, exist_ok=True)
        np.save(cache, docs)
    return docs, encode(questions), {}


def bm25_scores(chunks: list[Chunk], texts: list[str]) -> np.ndarray:
    """Keyword baseline: no meaning, only shared words. One row per text."""
    from rank_bm25 import BM25Okapi

    def tokens(text: str) -> list[str]:
        return re.findall(r"[a-z0-9]+", text.lower())

    bm25 = BM25Okapi([tokens(c.embed_text) for c in chunks])
    return np.array([bm25.get_scores(tokens(t)) for t in texts])


def search_plans(questions: list[str], goldens_path: Path) -> list:
    """The LLM's SearchPlan for each question, cached so a re-run costs nothing
    and gives the same plans."""
    from legal_rag.retrieval.rewrite import SearchPlan, rewrite

    cache = CACHE / f"rewrites_{goldens_path.stem}.json"
    saved = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    plans = []
    for q in questions:
        if q not in saved:
            saved[q] = rewrite(q).model_dump(mode="json")
            print(f"  {q[:60]!r} -> {saved[q]['acts']} {saved[q]['legal_query'][:60]!r}")
        plans.append(SearchPlan.model_validate(saved[q]))
    CACHE.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(saved, indent=2, ensure_ascii=False), encoding="utf-8")
    return plans


def orders_for(rows: np.ndarray, groups: list[list[int]], allowed: list[np.ndarray | None]) -> list[list[int]]:
    """Per question: best score over its queries (rows), chunks outside its
    Acts pushed to the bottom, then chunk indexes best-first."""
    orders = []
    for group, mask in zip(groups, allowed, strict=True):
        best = rows[group].max(axis=0).astype(float)
        if mask is not None:
            best[~mask] = -np.inf
        orders.append(list(np.argsort(-best)))
    return orders


def rerank_orders(reranker, chunks: list[Chunk], texts: list[list[str]],
                  orders: list[list[int]]) -> list[list[int]]:
    """Re-order each question's top RERANK_TOP chunks with the cross-encoder,
    which reads question and chunk together. With several texts per question
    (original + rewrite), a chunk keeps its best score."""
    new_orders = []
    for group, order in zip(texts, orders, strict=True):
        top = order[:RERANK_TOP]
        pairs = [(t, chunks[i].embed_text) for t in group for i in top]
        scores = np.array(reranker.predict(pairs)).reshape(len(group), len(top)).max(axis=0)
        new_orders.append([top[j] for j in np.argsort(-scores)] + order[RERANK_TOP:])
    return new_orders


def misses(goldens: list[dict], rankings: list[list[set[str]]], chunks_k: int = 10) -> list[dict]:
    """Questions whose expected section is not in the top 10: what came instead."""
    out = []
    for g, ranks in zip(goldens, rankings, strict=True):
        if not any(ids & g["expected"] for ids in ranks[:chunks_k]):
            out.append({"id": g["id"], "expected": sorted(g["expected"]),
                        "got_top3": [sorted(ids) for ids in ranks[:3]]})
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", default=list(MODELS), choices=list(MODELS))
    parser.add_argument("--no-rerank", action="store_true")
    parser.add_argument("--goldens", type=Path, default=GOLDENS)
    parser.add_argument("--rewrite", action="store_true")
    parser.add_argument("--keep-original", action="store_true",
                        help="with --rewrite: also search with the user's own words")
    parser.add_argument("--no-act-filter", action="store_true",
                        help="with --rewrite: do not limit the search to the Acts the LLM named")
    args = parser.parse_args()
    report_path = REPORT if args.goldens == GOLDENS else REPORT.with_name(
        f"embedding_eval_{args.goldens.stem}.json")

    print("Building chunks from the four Acts (about 2 minutes) ...")
    chunks = build_chunks()
    goldens = load_goldens(args.goldens)
    questions = [g["question"] for g in goldens]
    print(f"{len(chunks)} chunks, {len(goldens)} questions")

    # What each question searches with: itself, or the LLM's queries + Act filter
    if args.rewrite:
        print("\n=== rewriting questions (Claude) ===")
        plans = search_plans(questions, args.goldens)
        own = args.keep_original
        query_lists = [([q] if own else []) + plan.queries for q, plan in zip(questions, plans, strict=True)]
        chunk_acts = np.array([c.act for c in chunks])
        allowed = [np.isin(chunk_acts, [a.value for a in plan.acts])
                   if plan.acts and not args.no_act_filter else None for plan in plans]
        rerank_texts = [([q] if own else []) + [plan.legal_query]
                        for q, plan in zip(questions, plans, strict=True)]
    else:
        query_lists = [[q] for q in questions]
        allowed = [None] * len(questions)
        rerank_texts = [[q] for q in questions]
    texts = [t for group in query_lists for t in group]           # all queries, flat
    groups, start = [], 0
    for group in query_lists:                                     # which rows belong to which question
        groups.append(list(range(start, start + len(group))))
        start += len(group)
    suffix = ("+rewrite" + ("+original" if args.keep_original else "")
              + ("-nofilter" if args.no_act_filter else "")) if args.rewrite else ""

    # Phase 1: each model retrieves, one at a time, and is freed before the next
    orders_by_model: dict[str, list[list[int]]] = {}
    report: dict = {}
    for name in args.models:
        print(f"\n=== {name}{suffix} ===")
        started = time.time()
        try:
            if name == "bm25":
                rows, info = bm25_scores(chunks, texts), {}
            else:
                if name.startswith("openai") and not os.environ.get("OPENAI_API_KEY"):
                    print("skipped: OPENAI_API_KEY is not set")
                    continue
                embed = embed_openai if name.startswith("openai") else embed_hf
                docs, queries, info = embed(MODELS[name], chunks, texts, name)
                rows = queries @ docs.T
            orders = orders_for(rows, groups, allowed)
        except Exception as error:  # noqa: BLE001 - one model failing (gated, no key, no memory) must not stop the others
            print(f"skipped: {type(error).__name__}: {error}")
            free_memory()
            continue
        info["seconds"] = round(time.time() - started)
        plain = [ranked_sections(o, chunks) for o in orders]
        report[name + suffix] = {"info": info, "embedding": score(goldens, plain),
                                 "misses": misses(goldens, plain)}
        orders_by_model[name + suffix] = orders

    # Phase 2: the reranker loads only now, when no embedding model is in memory
    if not args.no_rerank and orders_by_model:
        from sentence_transformers import CrossEncoder

        print("\n=== reranker ===")
        reranker = CrossEncoder(RERANKER, max_length=MAX_TOKENS)
        for name, orders in orders_by_model.items():
            reranked = [ranked_sections(o, chunks)
                        for o in rerank_orders(reranker, chunks, rerank_texts, orders)]
            report[name]["reranked"] = score(goldens, reranked)
            report[name]["misses_reranked"] = misses(goldens, reranked)

    report = (json.loads(report_path.read_text()) if report_path.exists() else {}) | report   # keep earlier runs
    print("\n" + f"{'model':<34}{'R@1':>6}{'R@5':>6}{'R@10':>6}{'MRR':>6}   |  reranked:"
          f"{'R@1':>6}{'R@5':>6}{'R@10':>6}{'MRR':>6}")
    for name, entry in report.items():
        e = entry["embedding"]["all"]
        r = entry.get("reranked", {}).get("all", {})
        print(f"{name:<34}" + "".join(f"{e[m]:>6}" for m in ("R@1", "R@5", "R@10", "MRR"))
              + "   |           " + "".join(f"{r.get(m, '-'):>6}" for m in ("R@1", "R@5", "R@10", "MRR")))
    report_path.parent.mkdir(exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2))
    print(f"\nFull report (per Act, misses, chunk token lengths): {report_path}")


if __name__ == "__main__":
    main()
