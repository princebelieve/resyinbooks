"""Prepend a trim-size front cover to the print interior for digital stores."""
from __future__ import annotations
import sys
from pathlib import Path
import pymupdf

if len(sys.argv) != 4:
    raise SystemExit("Usage: build_online_store_pdf.py FRONT_COVER.png INTERIOR.pdf OUTPUT.pdf")

cover_path, interior_path, output_path = map(Path, sys.argv[1:])
interior = pymupdf.open(interior_path)
book = pymupdf.open()
front = book.new_page(width=432, height=648)
front.insert_image(front.rect, filename=str(cover_path), keep_proportion=False)
book.insert_pdf(interior)
# Restore page links explicitly and shift each destination by the cover page.
for index, source_page in enumerate(interior):
    for link in source_page.get_links():
        if link.get("page", -1) < 0:
            continue
        book[index + 1].insert_link({
            "kind": pymupdf.LINK_GOTO,
            "from": link["from"],
            "page": link["page"] + 1,
            "to": link.get("to", pymupdf.Point(0, 0)),
            "zoom": link.get("zoom", 0),
        })
book.set_metadata({
    "title": "Revision Handbook for WAEC/NECO Geography",
    "author": "Prof. Johnson Agharese Egonmwan",
    "subject": "Senior secondary Geography revision and practice",
    "keywords": "Geography, WAEC, NECO, Nigeria, revision, map work",
})
book.save(output_path, garbage=4, deflate=True)
print(f"Created {output_path}: {len(book)} pages; front cover + {len(interior)} interior pages.")
