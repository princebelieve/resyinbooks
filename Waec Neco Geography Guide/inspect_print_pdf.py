"""Inspect rendered publication PDF text, page count and section starts."""
from __future__ import annotations
from pathlib import Path
import re, sys
import json

LIB = Path(r"C:\Users\ASUS\Resyin Books\Serenity and Tranquillity\Codex_Working_Files\.python_libs")
sys.path.insert(0, str(LIB))
import pymupdf

path = Path(sys.argv[1] if len(sys.argv) > 1 else "Revision_Handbook_6x9_Print_Interior.pdf")
doc = pymupdf.open(path)
text_path = path.with_name(path.stem + "_EXTRACTED.txt")
text_path.write_text("\n".join(f"\n--- PAGE {i+1} ---\n{page.get_text()}" for i, page in enumerate(doc)), encoding="utf-8")
print(f"PAGES: {len(doc)}")
print(f"EXTRACTED TEXT: {text_path}")
for i in range(min(5, len(doc))):
    print(f"\n--- PAGE {i+1} ---\n{doc[i].get_text()[:1600]}")
titles = [
    "Introduction to Geography", "The Earth and the Solar System", "Map Reading and Interpretation",
    "Rocks, Minerals and Weathering", "Landforms and Their Development", "Weather and Climate",
    "Vegetation, Soils and Conservation", "Population Geography", "Settlement Geography",
    "Economic Activities and Resources", "Transportation and Communication", "Trade and Tourism",
    "Manufacturing Industries", "Natural Resources, Energy and Conservation", "Regional Geography of Nigeria",
    "Africa and the World", "Practical Geography and Fieldwork", "Examination Practice and Model Answers",
]
print("\nCHAPTER HEADING PAGES")
page_map: dict[str, int] = {}
for n, title in enumerate(titles, 1):
    full_title = f"Chapter {n} — {title}".casefold()
    found = [i + 1 for i, page in enumerate(doc[3:], start=3)
             if full_title in " ".join(page.get_text().split()).casefold()]
    print(n, found)
    if found:
        page_map[f"Chapter {n}"] = min(found)
back_headings = [
    ("Appendix A", "Appendix A. Geography formula sheet"),
    ("Appendix B", "Appendix B. Geography glossary"),
    ("Appendix C", "Appendix C. Figure index"),
    ("Appendix D", "Appendix D. Consolidated answer guide"),
    ("References", "References"),
]
start_back = page_map.get("Chapter 18", len(doc))
for key, title in back_headings:
    found = [i + 1 for i, page in enumerate(doc[start_back:], start=start_back)
             if any(line.strip().casefold().startswith(title.casefold())
                    for line in page.get_text().splitlines())]
    print(title, found)
    if found:
        page_map[key] = min(found)
page_data = json.dumps({"pages": page_map, "total": len(doc)}, indent=2)
Path("TOC_PAGE_MAP_PDF.json").write_text(page_data, encoding="utf-8")
Path("TOC_PAGE_MAP.json").write_text(page_data, encoding="utf-8")
print("\nCONTENTS PAGES")
for i, page in enumerate(doc):
    txt = page.get_text()
    if re.search(r"(?im)^Contents\s*$", txt):
        print(f"--- PAGE {i+1} ---\n{txt[:5000]}")
print("\nBACK MATTER PAGE SAMPLES")
for i in list(range(max(0, len(doc)-15), len(doc))):
    print(f"--- PAGE {i+1} ---\n{doc[i].get_text()[:500]}")
