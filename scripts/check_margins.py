import collections
import re

import pdfplumber

pdf = pdfplumber.open("data/raw/bns_2023.pdf")
kinds: collections.Counter[str] = collections.Counter()

for num, page in enumerate(pdf.pages, start=1):
    if num % 2 == 1:          # odd page: skip, we're checking even pages only
        continue
    rows = collections.defaultdict(list)
    for w in page.extract_words(x_tolerance=1):
        if w["x0"] >= 480:    # right margin
            rows[round(w["top"])].append(w["text"])
    for top, words in rows.items():
        text = " ".join(words)
        if re.fullmatch(r"\d+ of \d{4}\.?", text):
            kinds["citation"] += 1
        else:
            kinds["OTHER"] += 1
            print(num, top, text)  # show every surprise

print(kinds)
