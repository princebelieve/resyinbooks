"""Render each print-interior page to a thumbnail for full-layout contact sheets."""
from pathlib import Path
import pymupdf

source = pymupdf.open("Revision_Handbook_6x9_Print_Interior.pdf")
out = Path("PAGE_QC")
out.mkdir(exist_ok=True)
for number, page in enumerate(source, 1):
    pix = page.get_pixmap(matrix=pymupdf.Matrix(0.55, 0.55), alpha=False)
    pix.save(out / f"page_{number:03}.png")
print(f"Rendered all {len(source)} print pages to {out}.")
