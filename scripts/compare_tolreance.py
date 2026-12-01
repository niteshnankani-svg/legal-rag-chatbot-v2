import re
from collections import Counter
from pathlib import Path

import pdfplumber

DICTIONARY = {w.strip().lower()
              for w in Path("/usr/share/dict/words").read_text().splitlines()}
ACTS = {"BNS": "bns_2023.pdf", "BNSS": "bnss_2023.pdf",
        "BSA": "bsa_2023.pdf", "DPDP": "dpdp_2023.pdf"}


def unknown_words(text: str) -> Counter[str]:
    words = re.findall(r"[a-z]+", text.lower())
    return Counter(w for w in words if len(w) > 2 and w not in DICTIONARY)


for act, filename in ACTS.items():
    at_1: Counter[str] = Counter()
    at_05: Counter[str] = Counter()
    with pdfplumber.open(f"data/raw/{filename}") as pdf:
        for page in pdf.pages:
            at_1 += unknown_words(page.extract_text(x_tolerance=1) or "")
            at_05 += unknown_words(page.extract_text(x_tolerance=0.5) or "")
    fixed = at_1 - at_05   # unknown at 1, gone at 0.5: glues that got split
    new = at_05 - at_1     # unknown only at 0.5: possible broken words
    print(f"\n{act}: unknown words at 1 = {sum(at_1.values())}, at 0.5 = {sum(at_05.values())}")
    print("  fixed by 0.5:", fixed.most_common(8))
    print("  new at 0.5:  ", new.most_common(8))
