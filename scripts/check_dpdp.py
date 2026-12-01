import pandas as pd
import pdfplumber

from legal_rag.ingestion.parse import group_lines

df = pd.read_csv("reports/triage.csv")
pages = df[(df.act == "DPDP") & (df.route == "single_column")].page_num

with pdfplumber.open("data/raw/dpdp_2023.pdf") as pdf:
    for num in pages:
        words = pdf.pages[num -
                          1].extract_words(x_tolerance=1, extra_attrs=["size"])
        lines = group_lines(words)

        def size(line):
            sizes = [w["size"] for w in words if abs(w["top"] - line.top) <= 3]
            return round(sum(sizes) / len(sizes), 1)

        print(f"\n--- page {num} ---")
        for line in lines[:1] + lines[-4:]:
            print(
                f"top={line.top:6.1f} x0={line.x0:5.1f} size={size(line):4} | {line.text[:70]}")
