from pathlib import Path
import sys
sys.path.insert(0, r"C:\Users\ASUS\Resyin Books\Serenity and Tranquillity\Codex_Working_Files\.python_libs")
import pymupdf

src = Path("Revision_Handbook_6x9_Print_Interior.pdf")
doc = pymupdf.open(src)
# Current-layout samples include newly added syllabus figures, practical work and back matter.
pages = (1, 2, 3, 4, 14, 15, 21, 22, 32, 33, 87, 94, 104, 108)
for number in pages:
    if number > len(doc):
        raise SystemExit(f"Requested QA page {number} exceeds the current PDF ({len(doc)} pages).")
    page = doc[number - 1]
    pix = page.get_pixmap(matrix=pymupdf.Matrix(1.35, 1.35), alpha=False)
    pix.save(f"PDF_QC_PAGE_{number:03}.png")
print(f"Rendered {len(pages)} selected current-layout pages from the {len(doc)}-page PDF.")
