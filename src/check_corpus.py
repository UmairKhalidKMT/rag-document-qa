import sys
from pathlib import Path
from pypdf import PdfReader
import re

terms = [t.lower() for t in sys.argv[1:]]
for p in sorted(Path("data").glob("*.pdf")):
    r = PdfReader(p)
    print(p.name, len(r.pages), "pages")
    for i, page in enumerate(r.pages, 1):
        text = (page.extract_text() or "").lower()
        for t in terms:
            if re.search(t, text):
                print(f"  '{t}' on page {i}")