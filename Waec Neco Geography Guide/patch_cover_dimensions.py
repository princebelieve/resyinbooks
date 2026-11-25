"""Restore exact inch dimensions after Edge rounds page boxes to 0.01 in."""
import sys
from pathlib import Path
sys.path.insert(0, r"C:\Users\ASUS\Resyin Books\Serenity and Tranquillity\Codex_Working_Files\.python_libs")
import pymupdf
from build_cover import TRIM_W,BLEED,SPINE_PER_PAGE

if len(sys.argv)<3:raise SystemExit("Usage: patch_cover_dimensions.py COVER.pdf PAGE_COUNT")
path=Path(sys.argv[1]);pages=int(sys.argv[2]);width_pt=(2*TRIM_W+pages*SPINE_PER_PAGE+2*BLEED)*72;height_pt=9.25*72
doc=pymupdf.open(path)
if len(doc)!=1:raise SystemExit(f"Expected one cover page; found {len(doc)}")
page=doc[0]
page.set_mediabox(pymupdf.Rect(0,0,width_pt,height_pt))
temp=path.with_name(path.stem+"_exact.pdf")
doc.save(temp,garbage=4,deflate=True)
doc.close()
temp.replace(path)
print(f"Exact cover MediaBox: {width_pt:.5f} x {height_pt:.3f} pt ({width_pt/72:.5f} x {height_pt/72:.3f} in)")
