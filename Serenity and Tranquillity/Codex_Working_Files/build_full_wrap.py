from __future__ import annotations

import base64
from pathlib import Path
import sys


PROJECT = Path(__file__).resolve().parents[1]
ROOT = PROJECT.parent
BASELINES = PROJECT / "Codex_Working_Files" / "Source_Baselines"
REFERENCE = BASELINES / "Serenity_and_Tranquillity_Full_Wrap_A5_339p_Reference.jpg"
DELIVERY = PROJECT / "For_Professor"
UPLOAD = DELIVERY / "Resyin_Publications_Upload"
PAGES = 346
REFERENCE_PAGES = 339
TRIM_W_PT = 420.96
TRIM_H_PT = 595.32
BLEED_PT = 9.0
PAPER_CALIPER_IN = 0.0025  # retain the cream-stock basis used by the professor-sent wrap
SPINE_PT = PAGES * PAPER_CALIPER_IN * 72
REFERENCE_WRAP_W_PT = 921.02
WRAP_H_PT = 613.30
WRAP_W_PT = REFERENCE_WRAP_W_PT + (PAGES - REFERENCE_PAGES) * PAPER_CALIPER_IN * 72
ISBN = "978-978-965-123-4"

sys.path.insert(0, str(PROJECT / "Codex_Working_Files" / ".python_libs"))
import pymupdf  # noqa: E402

pdf_out = DELIVERY / "Serenity_and_Tranquillity_Full_Wrap.pdf"
png_out = DELIVERY / "Serenity_and_Tranquillity_Full_Wrap_300dpi.png"
svg_out = DELIVERY / "Serenity_and_Tranquillity_Full_Wrap.svg"

cover_bytes = REFERENCE.read_bytes()
doc = pymupdf.open()
page = doc.new_page(width=WRAP_W_PT, height=WRAP_H_PT)
page.insert_image(page.rect, stream=cover_bytes)
doc.set_metadata({
    "title": "Serenity and Tranquillity — Paperback Full-Wrap Cover",
    "author": "Resyin (NG) Consults",
    "subject": f"346-page A5 paperback cover; supplied ISBN {ISBN}",
})
doc.save(pdf_out, garbage=4, deflate=True)
doc.close()

check = pymupdf.open(pdf_out)
if len(check) != 1:
    raise RuntimeError(f"Expected a one-page wrap PDF; found {len(check)} pages")
page = check[0]
if abs(page.rect.width - WRAP_W_PT) > 0.02 or abs(page.rect.height - WRAP_H_PT) > 0.02:
    raise RuntimeError(f"Unexpected wrap size: {page.rect}")
pix = page.get_pixmap(matrix=pymupdf.Matrix(300 / 72, 300 / 72), alpha=False)
pix.save(png_out)
check.close()

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WRAP_W_PT/72:.5f}in" height="{WRAP_H_PT/72:.5f}in" viewBox="0 0 {WRAP_W_PT:.2f} {WRAP_H_PT:.2f}">
<image x="0" y="0" width="{WRAP_W_PT:.2f}" height="{WRAP_H_PT:.2f}" preserveAspectRatio="none" href="data:image/jpeg;base64,{base64.b64encode(cover_bytes).decode('ascii')}"/>
</svg>'''
svg_out.write_text(svg, encoding="utf-8")

spec = (
    "Paperback full-wrap specification\n"
    f"Trim: {TRIM_W_PT/72:.5f} x {TRIM_H_PT/72:.5f} in (A5 interior)\n"
    f"Page count: {PAGES}\n"
    "Paper basis: cream stock, matching the professor-sent 339-page cover\n"
    f"Spine: {PAGES * PAPER_CALIPER_IN:.5f} in ({SPINE_PT:.2f} pt)\n"
    "Bleed: 0.125 in\n"
    f"Full cover: {WRAP_W_PT/72:.5f} x {WRAP_H_PT/72:.5f} in\n"
    f"ISBN: {ISBN}\n"
    "The existing back cover, spine artwork, barcode and front cover are preserved.\n"
    f"Reference artwork: {REFERENCE.name} (339-page professor-sent edition); spine extended for {PAGES} pages.\n"
)
spec_out = DELIVERY / "Serenity_and_Tranquillity_Full_Wrap_Specifications.txt"
spec_out.write_text(spec, encoding="utf-8")

UPLOAD.mkdir(parents=True, exist_ok=True)
for src, name in [
    (pdf_out, "serenity-and-tranquillity-johnson-egonmwan-full-wrap.pdf"),
    (png_out, "serenity-and-tranquillity-johnson-egonmwan-full-wrap.png"),
    (svg_out, "serenity-and-tranquillity-johnson-egonmwan-full-wrap.svg"),
    (spec_out, "serenity-and-tranquillity-full-wrap-specifications.txt"),
]:
    (UPLOAD / name).write_bytes(src.read_bytes())

print(f"One-page full wrap: {WRAP_W_PT/72:.5f} x {WRAP_H_PT/72:.5f} in")
print(f"346-page spine: {PAGES * PAPER_CALIPER_IN:.5f} in")
print(f"PNG raster: {pix.width} x {pix.height} px at 300 dpi")
print(f"Preserved artwork: {REFERENCE}")
print(pdf_out)
print(png_out)
