"""Add chapter and back-matter bookmarks to the print and store PDFs."""
from __future__ import annotations
import json
from pathlib import Path
import pymupdf

page_map = json.loads(Path("TOC_PAGE_MAP_PDF.json").read_text(encoding="utf-8"))["pages"]
titles = [
    "Introduction to Geography", "The Earth and the Solar System", "Map Reading and Interpretation",
    "Rocks, Minerals and Weathering", "Landforms and Their Development", "Weather and Climate",
    "Vegetation, Soils and Conservation", "Population Geography", "Settlement Geography",
    "Economic Activities and Resources", "Transportation and Communication", "Trade and Tourism",
    "Manufacturing Industries", "Natural Resources, Energy and Conservation", "Regional Geography of Nigeria",
    "Africa and the World", "Practical Geography and Fieldwork", "Examination Practice and Model Answers",
]
toc = [[1, f"Chapter {n} — {title}", page_map[f"Chapter {n}"]]
       for n, title in enumerate(titles, 1)]
toc.extend([
    [1, "Appendix A. Geography formula sheet", page_map["Appendix A"]],
    [1, "Appendix B. Geography glossary", page_map["Appendix B"]],
    [1, "Appendix C. Figure index", page_map["Appendix C"]],
    [1, "Appendix D. Consolidated answer guide", page_map["Appendix D"]],
    [1, "References", page_map["References"]],
])
for filename in ("Revision_Handbook_6x9_Print_Interior.pdf",
                 "Revision_Handbook_Online_Store_Front_Cover_First.pdf"):
    path = Path(filename)
    doc = pymupdf.open(path)
    shift = 1 if "Online_Store" in filename else 0
    doc.set_toc([[level, title, page + shift] for level, title, page in toc])
    temp = path.with_name(path.stem + ".nav.tmp.pdf")
    doc.save(temp, garbage=4, deflate=True)
    doc.close()
    temp.replace(path)
    print(f"Added {len(toc)} navigation bookmarks to {filename}.")
