import collections
import re

import pandas as pd
import pdfplumber

df = pd.read_csv("reports/scan_tol1.csv")
odd_body = df[(df.act == "BNSS") & (df.role == "body")
              & (df.page_num % 2 == 1)].page_num
pdf = pdfplumber.open("data/raw/bnss_2023.pdf")
kinds: collections.Counter[str] = collections.Counter()

for num in odd_body:
    rows = collections.defaultdict(list)
    for w in pdf.pages[num - 1].extract_words(x_tolerance=1):
        if w["x0"] < 110:  # left margin
            rows[round(w["top"])].append(w["text"])
    for top, words in rows.items():
        text = " ".join(words)
        if re.fullmatch(r"\d+ of \d{4}\.?", text):
            kinds["citation"] += 1
        else:
            kinds["OTHER"] += 1
            print(num, top, text)

print(kinds)
