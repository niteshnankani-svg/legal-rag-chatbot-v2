import pandas as pd

df = pd.read_csv("reports/scan_tol1.csv")

# pages with sideways text (signature stamps etc.)
print("=== rotated characters ===")
print(df[df.rotated_chars > 0][["act", "page_num", "role", "rotated_chars"]])

# margin words on law pages, split by even/odd page
law = df[df.role.isin(["body", "schedule"])].copy()
law["side"] = law.page_num.mod(2).map({0: "even", 1: "odd"})
summary = law.groupby(["act", "role", "side"]).agg(
    pages=("page_num", "count"),
    left=("left_margin_words", "sum"),
    right=("right_margin_words", "sum"),
)
print("\n=== margin words on law pages ===")
print(summary)
