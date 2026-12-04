import sys
import pdfplumber

path, page_num = sys.argv[1], int(sys.argv[2])
with pdfplumber.open(path) as pdf:
    page = pdf.pages[page_num - 1]
    print("drawn lines:", len(page.lines), "| rectangles:", len(page.rects))

    tables = page.find_tables()
    print("tables found:", len(tables))
    for t in tables:
        rows = t.extract()
        print("columns:", len(rows[0]), "| rows:", len(rows))
        for row in rows[:4]:
            print(row)
