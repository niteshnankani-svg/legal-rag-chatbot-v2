import sys
import pdfplumber

path, page_num = sys.argv[1], int(sys.argv[2])
with pdfplumber.open(path) as pdf:
    page = pdf.pages[page_num - 1]
    print("lines:", [(round(l["top"]), round(l["x0"]), round(l["x1"]))
          for l in page.lines])
    words = page.extract_words(x_tolerance=1)
    current = None
    for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        top = round(w["top"])
        if current is None or abs(top - current) > 2:
            print(f"\ntop={top:4} ", end="")
            current = top
        print(f"[{round(w['x0'])}]{w['text']} ", end="")
    print()
