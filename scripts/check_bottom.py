import pandas as pd
import pdfplumber

from legal_rag.ingestion.parse import parse_gazette_page
from legal_rag.ingestion.parse_models import ElementKind

df = pd.read_csv("reports/triage.csv")
FILES = {"BNS": "bns_2023.pdf", "BNSS": "bnss_2023.pdf", "BSA": "bsa_2023.pdf"}

for act, filename in FILES.items():
    pages = df[(df.act == act) & (df.route == "gazette_body")].page_num
    lowest = []        # the lowest law line on each page
    with pdfplumber.open(f"data/raw/{filename}") as pdf:
        for num in pages:
            law = [e for e in parse_gazette_page(pdf.pages[num - 1], act, num)
                   if e.kind == ElementKind.LAW_LINE]
            if law:
                last = max(law, key=lambda e: e.top)
                lowest.append((num, round(last.top, 1), last.text))
    tops = pd.Series([top for _, top, _ in lowest])
    print(f"\n{act}: {len(lowest)} pages, lowest law line top: "
          f"median {tops.median()}, max {tops.max()}")
    for num, top, text in sorted(lowest, key=lambda x: -x[1])[:5]:
        print(f"  page {num:3}  top={top:6.1f} | {text[:80]}")
