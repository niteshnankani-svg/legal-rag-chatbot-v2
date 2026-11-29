import pandas as pd

for tol in (3, 1):
    df = pd.read_csv(f"reports/scan_tol{tol}.csv")
    summary = df.groupby("act").agg(
        pages=("page_num", "count"),
        glued_pages=("long_token_ratio", lambda s: (s > 0.01).sum()),
        worst_ratio=("long_token_ratio", "max"),
        garbled=("garbled_count", "sum"),
    )
    print(f"\n=== x_tolerance={tol} ===")
    print(summary)
