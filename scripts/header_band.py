import pandas as pd
import pdfplumber


import pandas as pd
import pdfplumber

GAZETTE = {"BNS": "bns_2023.pdf",
           "BNSS": "bnss_2023.pdf", "BSA": "bsa_2023.pdf"}

for act in GAZETTE:
    df = pd.read_csv("reports/scan_tol1.csv")
    body_pages = df[(df.role == "body") & (df.act == act)].page_num
    pdf = pdfplumber.open(f"data/raw/{GAZETTE[act]}")
    results = []
    for num in body_pages:
        words = pdf.pages[num - 1].extract_words(x_tolerance=1)
        rules = [w for w in words if w["text"].startswith("_____")]
        if not rules:
            print(act, "no rule line on page", num)
            continue
        rule_top = rules[0]["top"]
        content_top = min(w["top"] for w in words if w["top"] > rule_top)
        if content_top < rule_top:
            print(
                f"{act} page {num}: content at {content_top} is above rule at {rule_top}")
        results.append({"page": num, "rule_top": rule_top,
                       "content_top": content_top})
    out = pd.DataFrame(results)
    print(act, "lowest rule line   (max rule_top):   ",
          round(out.rule_top.max(), 1))
    print(act, "highest law start  (min content_top):",
          round(out.content_top.min(), 1))


pdf = pdfplumber.open("data/raw/bnss_2023.pdf")
results = []

for num in body_pages:
    words = pdf.pages[num - 1].extract_words(x_tolerance=1)

    # find the rule line (TODO 2)
    rules = [w for w in words if w["text"].startswith("_____")]
    if not rules:                                  # indented: inside the loop
        print("no rule line on page", num)
        continue
    rule_top = rules[0]["top"]

    # first word below the rule line (TODO 3)
    content_top = min(w["top"] for w in words if w["top"] > rule_top)

    # your sanity check: good idea, kept
    if content_top < rule_top:
        print(
            f"page {num}: content at {content_top} is above rule at {rule_top}")

    results.append({"page": num, "rule_top": rule_top,
                   "content_top": content_top})

out = pd.DataFrame(results)
print("lowest rule line   (max rule_top):   ", round(out.rule_top.max(), 1))
print("highest law start  (min content_top):", round(out.content_top.min(), 1))
