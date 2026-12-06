"""Step 10d: does search INSIDE Postgres find what the numpy test found?

What: runs the 48 formal + 24 plain golden questions through SQL search in
      five modes, on Docker and/or Supabase, and times every search.
  vector           pgvector cosine only (should match Step 10a's Arctic numbers)
  keyword          Postgres full-text only (close to BM25, not identical)
  hybrid           vector + keyword, merged by RRF
  hybrid+rewrite   own words + Claude's rewrite (D40), all lists merged by RRF
  +rerank          the reranker re-orders the top 30 of hybrid+rewrite
Run:  uv run python scripts/eval_db_search.py --target both
      uv run python scripts/eval_db_search.py --target local --modes keyword   (no models)
Output: a table per database and reports/db_search_eval.json
"""
import argparse
import gc
import json
import statistics
import time
from pathlib import Path

import numpy as np

from legal_rag.evaluation.retrieval_metrics import load_goldens, ranked_sections, score
from legal_rag.retrieval.rewrite import SearchPlan, rewrite
from legal_rag.retrieval.search import Hit, hybrid_search, keyword_search, vector_search
from legal_rag.storage.db import connect, database_url

GOLDENS = [Path("data/eval/retriever_goldens.json"),
           Path("data/eval/plain_goldens.json")]
CACHE = Path("data/eval/cache")
REPORT = Path("reports/db_search_eval.json")
EMBED_MODEL = "Snowflake/snowflake-arctic-embed-l-v2.0"   # D39
RERANKER = "BAAI/bge-reranker-v2-m3"
RERANK_TOP = 30
MODES = ["vector", "keyword", "hybrid", "hybrid+rewrite", "+rerank"]


def plans_for(goldens: list[dict]) -> list[SearchPlan]:
    """Claude's plan per question, from the Step 10a cache when present."""
    saved: dict[str, dict] = {}
    for path in GOLDENS:
        cache = CACHE / f"rewrites_{path.stem}.json"
        if cache.exists():
            saved |= json.loads(cache.read_text(encoding="utf-8"))
    plans = []
    for g in goldens:
        if g["question"] not in saved:
            saved[g["question"]] = rewrite(
                g["question"]).model_dump(mode="json")
        plans.append(SearchPlan.model_validate(saved[g["question"]]))
    return plans


def embed_queries(texts: list[str]) -> dict[str, np.ndarray]:
    """Arctic query vectors for every distinct text, then free the model."""
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(EMBED_MODEL)
    vectors = model.encode_query(texts, normalize_embeddings=True)
    del model
    gc.collect()
    return dict(zip(texts, np.asarray(vectors, dtype=np.float32), strict=True))


def to_ranks(hits: list[Hit]) -> list[set[str]]:
    return ranked_sections([(h.section_id, h.refers_to) for h in hits])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--target", choices=["local", "supabase", "both"], default="local")
    parser.add_argument("--modes", nargs="+", choices=MODES, default=MODES)
    args = parser.parse_args()
    targets = ["local", "supabase"] if args.target == "both" else [args.target]
    needs_vectors = set(args.modes) - {"keyword"}

    goldens = [g for path in GOLDENS for g in load_goldens(path)]
    questions = [g["question"] for g in goldens]
    plans = plans_for(goldens) if {
        "hybrid+rewrite", "+rerank"} & set(args.modes) else []
    rewrite_texts = [[q, *p.queries]
                     for q, p in zip(questions, plans, strict=True)] if plans else []
    print(f"{len(goldens)} questions")

    vectors: dict[str, np.ndarray] = {}
    if needs_vectors:
        print("embedding questions with Arctic ...")
        vectors = embed_queries(
            sorted({t for ts in [questions, *rewrite_texts] for t in ts}))

    report: dict = {}
    # (text, chunk_id) -> score
    rerank_cache: dict[tuple[str, str], float] = {}
    reranker = None
    for target in targets:
        print(f"\n=== {target} ===")
        report[target] = {}
        with connect(database_url(target)) as conn:
            hits_by_mode: dict[str, list[list[Hit]]] = {}
            for mode in [m for m in args.modes if m != "+rerank"]:
                results, millis = [], []
                for i, q in enumerate(questions):
                    started = time.perf_counter()
                    if mode == "vector":
                        hits = hybrid_search(conn, [vectors[q]], [q])
                    elif mode == "keyword":
                        hits = keyword_search(conn, q)
                    elif mode == "hybrid":
                        hits = hybrid_search(conn, [vectors[q]], [q])
                    else:
                        texts = rewrite_texts[i]
                        hits = hybrid_search(
                            conn, [vectors[t] for t in texts], plans[i].queries)
                    millis.append((time.perf_counter() - started) * 1000)
                    results.append(hits)
                hits_by_mode[mode] = results
                report[target][mode] = summarize(goldens, results, millis)

            if "+rerank" in args.modes and "hybrid+rewrite" in hits_by_mode:
                if reranker is None:
                    from sentence_transformers import CrossEncoder
                    reranker = CrossEncoder(RERANKER, max_length=512)
                reranked = []
                for i, hits in enumerate(hits_by_mode["hybrid+rewrite"]):
                    top = hits[:RERANK_TOP]
                    texts = [questions[i], plans[i].legal_query]
                    todo = [(t, h) for t in texts for h in top if (
                        t, h.chunk_id) not in rerank_cache]
                    if todo:
                        scores = reranker.predict(
                            [(t, f"{h.header}\n{h.text}") for t, h in todo])
                        rerank_cache |= {(t, h.chunk_id): float(s) for (
                            t, h), s in zip(todo, scores, strict=True)}
                    best = {h.chunk_id: max(
                        rerank_cache[(t, h.chunk_id)] for t in texts) for h in top}
                    reranked.append(
                        sorted(top, key=lambda h: -best[h.chunk_id]) + hits[RERANK_TOP:])
                report[target]["+rerank"] = summarize(goldens, reranked, [])

    print(f"\n{'database':<10}{'mode':<16}{'set':<20}{'R@1':>6}{'R@5':>6}{'R@10':>6}{'MRR':>6}"
          f"{'median ms':>11}")
    for target, modes in report.items():
        for mode, entry in modes.items():
            for name, s in entry["scores"].items():
                print(f"{target:<10}{mode:<16}{name:<20}{s['R@1']:>6}{s['R@5']:>6}"
                      f"{s['R@10']:>6}{s['MRR']:>6}{entry['median_ms']:>11}")
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2))
    print(f"\nFull report (misses per mode): {REPORT}")


def summarize(goldens: list[dict], results: list[list[Hit]], millis: list[float]) -> dict:
    """Scores per golden set, the questions missed, and the median search time."""
    ranks = [to_ranks(hits) for hits in results]
    sets = sorted({g["set"] for g in goldens})
    scores = {name: score([g for g in goldens if g["set"] == name],
                          [r for g, r in zip(goldens, ranks, strict=True) if g["set"] == name])
              for name in sets}
    missed = [g["id"] for g, r in zip(goldens, ranks, strict=True)
              if not any(ids & g["expected"] for ids in r)]
    return {"scores": scores, "missed_top10": missed,
            "median_ms": round(statistics.median(millis), 1) if millis else "-"}


if __name__ == "__main__":
    main()
