"""Step 11 measurement: how long does ONE new question take, step by step?"""
import time

from sentence_transformers import CrossEncoder, SentenceTransformer

from legal_rag.retrieval.rewrite import rewrite
from legal_rag.retrieval.search import hybrid_search
from legal_rag.storage.db import connect, database_url

QUESTIONS = [   # new questions: none of these are in any cache
    "Someone hacked my Instagram and is posting my photos. Which law applies?",
    "Police called me to the station without any written notice. Is that allowed?",
    "Can a company keep a copy of my Aadhaar forever?",
]


def timed(label: str, times: dict, func, *args):
    """Run func(*args), record how many ms it took under `label`."""
    started = time.perf_counter()
    result = func(*args)
    times[label] = round((time.perf_counter() - started) * 1000)
    return result


def main() -> None:
    started = time.perf_counter()
    # 16-bit numbers: half the memory, same answers
    half = {"dtype": "float16"}
    embedder = SentenceTransformer(
        "Snowflake/snowflake-arctic-embed-l-v2.0", model_kwargs=half)
    reranker = CrossEncoder("BAAI/bge-reranker-v2-m3",
                            max_length=512, model_kwargs=half)

    print(
        f"models loaded once at start-up: {time.perf_counter() - started:.1f} s\n")

    with connect(database_url("local")) as conn:
        for question in QUESTIONS:
            times: dict[str, int] = {}
            plan = timed("1 rewrite (Claude)", times, rewrite, question)
            texts = [question, *plan.queries]
            vectors = timed("2 embed", times, embedder.encode_query, texts)
            hits = timed("3 search (SQL)", times, hybrid_search,
                         conn, list(vectors), plan.queries)
            pairs = [(t, f"{h.header}\n{h.text}")
                     for t in [question, plan.legal_query] for h in hits[:30]]
            timed("4 rerank (60 pairs)", times, reranker.predict, pairs)
            print(question[:60])
            for label, ms in times.items():
                print(f"   {label:<22}{ms:>6} ms")
            print(f"   {'TOTAL':<22}{sum(times.values()):>6} ms\n")


if __name__ == "__main__":
    main()
