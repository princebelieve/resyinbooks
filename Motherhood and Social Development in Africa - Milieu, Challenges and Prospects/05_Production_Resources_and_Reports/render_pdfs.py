"""Render print, digital and proof PDFs from the authoritative HTML source."""
from __future__ import annotations

import importlib.util
import re
import subprocess
import tempfile
import html
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
FINAL = BASE / "04_Final_Published_Books"
ART = BASE / "03_Cover_Designs"
BUILD = BASE / "05_Production_Resources_and_Reports"
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
MODULE = BUILD / "build_publications.py"
spec = importlib.util.spec_from_file_location("bookbuild", MODULE)
bookbuild = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bookbuild)


def chrome(args: list[str]) -> None:
    if not CHROME.exists():
        raise FileNotFoundError(f"Chrome not found: {CHROME}")
    with tempfile.TemporaryDirectory(prefix="resyin_chrome_") as profile:
        cmd = [str(CHROME), "--headless=new", "--disable-gpu", "--no-sandbox", "--disable-extensions", "--no-first-run", "--no-default-browser-check", f"--user-data-dir={profile}", *args]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if result.returncode:
            raise RuntimeError(f"Chrome failed: {result.stderr[-1400:]}\n{result.stdout[-500:]}")


def url(path: Path) -> str:
    return path.resolve().as_uri()


def render_pdf(source: Path, target: Path) -> None:
    chrome([f"--print-to-pdf={target}", "--no-pdf-header-footer", url(source)])
    if not target.exists() or target.stat().st_size < 5000:
        raise RuntimeError(f"No usable PDF output: {target}")


def pdf_page_count(path: Path) -> int:
    data = path.read_bytes()
    counts = [int(x) for x in re.findall(rb"/Count\s+(\d+)", data)]
    if counts:
        return max(counts)
    return len(re.findall(rb"/Type\s*/Page\b", data))


def add_pdf_outlines(path: Path, records: list[dict[str, str]]) -> None:
    data = path.read_bytes()
    objects = {int(m.group(1)): m.group(2) for m in re.finditer(rb"(?m)^(\d+) 0 obj\s*(.*?)\s*endobj", data, re.S)}
    trailer = re.search(rb"trailer\s*<<(.*?)>>\s*startxref\s*(\d+)", data, re.S)
    if not trailer:
        raise RuntimeError(f"Could not read PDF trailer: {path.name}")
    root_id = int(re.search(rb"/Root\s+(\d+)\s+0\s+R", trailer.group(1)).group(1))
    info_id = int(re.search(rb"/Info\s+(\d+)\s+0\s+R", trailer.group(1)).group(1))
    old_size = int(re.search(rb"/Size\s+(\d+)", trailer.group(1)).group(1))
    prev_xref = int(trailer.group(2))
    entries = [(i, r["text"]) for i, r in enumerate(records) if r["type"] == "h1" and r["text"] != "Contents"]
    outline_root = old_size
    first_item = outline_root + 1
    new_objects: list[tuple[int, bytes]] = []
    kids = []
    for i, (anchor_id, title) in enumerate(entries):
        oid = first_item + i
        prev = f"/Prev {oid-1} 0 R" if i else ""
        nxt = f"/Next {oid+1} 0 R" if i < len(entries)-1 else ""
        title_hex = ("FEFF" + title.encode("utf-16-be").hex().upper())
        body = f"<< /Title <{title_hex}> /Parent {outline_root} 0 R {prev} {nxt} /Dest /section-{anchor_id} >>".encode("ascii")
        new_objects.append((oid, body))
        kids.append(oid)
    tree = f"<< /Type /Outlines /First {kids[0]} 0 R /Last {kids[-1]} 0 R /Count {len(kids)} >>".encode("ascii")
    new_objects.insert(0, (outline_root, tree))

    root = objects[root_id].rstrip()
    root = root[:-2] + f" /Outlines {outline_root} 0 R /PageMode /UseOutlines >>".encode("ascii") if root.endswith(b">>") else root
    info = objects[info_id].rstrip()
    info = info[:-2] + (" /Author <FEFF" + bookbuild.AUTHOR.encode("utf-16-be").hex().upper() + "> /Subject <FEFF" + (bookbuild.TITLE + ": " + bookbuild.SUBTITLE + "; 2027 Edition").encode("utf-16-be").hex().upper() + "> >>").encode("ascii") if info.endswith(b">>") else info

    append = bytearray(b"\n")
    offsets: dict[int, int] = {}
    for oid, body in [(info_id, info), (root_id, root), *new_objects]:
        offsets[oid] = len(data) + len(append)
        append.extend(f"{oid} 0 obj\n".encode("ascii") + body + b"\nendobj\n")
    xref_offset = len(data) + len(append)
    append.extend(b"xref\n")
    for oid in (info_id, root_id):
        append.extend(f"{oid} 1\n{offsets[oid]:010d} 00000 n \n".encode("ascii"))
    append.extend(f"{outline_root} {len(new_objects)}\n".encode("ascii"))
    for oid, _ in new_objects:
        append.extend(f"{offsets[oid]:010d} 00000 n \n".encode("ascii"))
    size = max(old_size, max(offsets) + 1)
    append.extend(f"trailer\n<< /Size {size} /Root {root_id} 0 R /Info {info_id} 0 R /Prev {prev_xref} >>\nstartxref\n{xref_offset}\n%%EOF\n".encode("ascii"))
    path.write_bytes(data + append)


def make_wrap_html(path: Path, spine_in: float) -> None:
    total_w = 12.25 + spine_in
    spine_text = f"{bookbuild.TITLE} · {bookbuild.AUTHOR}"
    html = f'''<!doctype html><html><head><meta charset="utf-8"><style>
@page{{size:{total_w:.4f}in 9.25in;margin:0}}*{{box-sizing:border-box}}html,body{{margin:0;padding:0;width:{total_w:.4f}in;height:9.25in}}.spread{{display:flex;width:{total_w:.4f}in;height:9.25in;overflow:hidden}}.panel{{width:6.125in;height:9.25in;flex:none}}.panel img{{display:block;width:100%;height:100%}}.spine{{width:{spine_in:.4f}in;height:9.25in;flex:none;background:#0b2b18;color:#efb128;display:flex;align-items:center;justify-content:center;position:relative}}.spine span{{writing-mode:vertical-rl;transform:rotate(180deg);font:7pt Georgia,serif;letter-spacing:.04em;white-space:nowrap;overflow:hidden;max-height:8.6in}}.spine b{{color:#fff;margin:0 .12in}}
</style></head><body><div class="spread"><div class="panel"><img src="{url(ART / 'Motherhood_and_Social_Development_in_Africa_Back_Cover.png')}"></div><div class="spine"><span>{bookbuild.esc(spine_text)}</span></div><div class="panel"><img src="{url(ART / 'Motherhood_and_Social_Development_in_Africa_Front_Cover.png')}"></div></div></body></html>'''
    path.write_text(html, encoding="utf-8")


def make_mockup(path: Path) -> None:
    html = f'''<!doctype html><html><head><meta charset="utf-8"><style>html,body{{margin:0;width:1200px;height:900px;background:#f3efe4}}.stage{{width:1200px;height:900px;display:grid;place-items:center;perspective:1400px}}.book{{position:relative;width:410px;height:615px;transform:rotateY(-19deg) rotateX(2deg);transform-style:preserve-3d;filter:drop-shadow(22px 28px 20px #0005)}}.front{{width:100%;height:100%;object-fit:cover;display:block;border-radius:2px 5px 5px 2px}}.side{{position:absolute;left:-38px;top:8px;width:38px;height:598px;background:linear-gradient(90deg,#092213,#153b26);transform:skewY(-2deg);display:flex;align-items:center;justify-content:center;color:#efb128;font:12px Georgia;writing-mode:vertical-rl;transform-origin:right center;box-shadow:inset -3px 0 5px #0006}}.caption{{position:absolute;bottom:50px;right:58px;color:#25412f;font:18px Georgia;letter-spacing:.05em}}</style></head><body><div class="stage"><div class="book"><div class="side">MOTHERHOOD AND SOCIAL DEVELOPMENT IN AFRICA · 2027</div><img class="front" src="{url(ART / 'Motherhood_and_Social_Development_in_Africa_Front_Cover.png')}"></div><div class="caption">RESYIN (NG) CONSULTS</div></div></body></html>'''
    path.write_text(html, encoding="utf-8")


def make_editable_svg(path: Path, spine_in: float) -> None:
    width = 12.25 + spine_in
    spine_px = spine_in * 100
    panel = 612.5
    height = 925
    back = "Motherhood_and_Social_Development_in_Africa_Back_Cover.png"
    front = "Motherhood_and_Social_Development_in_Africa_Front_Cover.png"
    title = bookbuild.esc(bookbuild.TITLE.upper() + " · 2027")
    svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{width:.4f}in" height="9.25in" viewBox="0 0 {width*100:.2f} 925">
<image x="0" y="0" width="{panel}" height="925" preserveAspectRatio="none" xlink:href="{back}"/>
<rect x="{panel}" y="0" width="{spine_px:.2f}" height="925" fill="#092b18"/>
<image x="{panel+spine_px:.2f}" y="0" width="{panel}" height="925" preserveAspectRatio="none" xlink:href="{front}"/>
<text x="{panel+spine_px/2:.2f}" y="462.5" text-anchor="middle" transform="rotate(-90 {panel+spine_px/2:.2f} 462.5)" fill="#efb128" font-family="Georgia" font-weight="bold" font-size="12">{title}</text>
</svg>'''
    path.write_text(svg, encoding="utf-8")


def make_editable_svg(path: Path, spine_in: float) -> None:
    width = 12.25 + spine_in
    spine_px = spine_in * 100
    panel = 612.5
    height = 925
    back = "Motherhood_and_Social_Development_in_Africa_Back_Cover.png"
    front = "Motherhood_and_Social_Development_in_Africa_Front_Cover.png"
    title = bookbuild.esc(bookbuild.TITLE.upper() + " · 2027")
    svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{width:.4f}in" height="9.25in" viewBox="0 0 {width*100:.2f} 925">
<image x="0" y="0" width="{panel}" height="925" preserveAspectRatio="none" xlink:href="{back}"/>
<rect x="{panel}" y="0" width="{spine_px:.2f}" height="925" fill="#092b18"/>
<image x="{panel+spine_px:.2f}" y="0" width="{panel}" height="925" preserveAspectRatio="none" xlink:href="{front}"/>
<text x="{panel+spine_px/2:.2f}" y="462.5" text-anchor="middle" transform="rotate(-90 {panel+spine_px/2:.2f} 462.5)" fill="#efb128" font-family="Georgia" font-weight="bold" font-size="12">{title}</text>
</svg>'''
    path.write_text(svg, encoding="utf-8")


def main() -> None:
    FINAL.mkdir(parents=True, exist_ok=True)
    ART.mkdir(parents=True, exist_ok=True)
    records, _ = bookbuild.run_html()
    bookbuild.build_docx(records)
    bookbuild.build_epub(records)

    online_html = BUILD / "online_book.html"
    cover_name = "Motherhood_and_Social_Development_in_Africa_Front_Cover.png"
    cover_uri = (ART / cover_name).as_uri()
    online_content = bookbuild.html_document(records, include_cover=True).replace(f'src="{cover_name}"', f'src="{cover_uri}"')
    online_html.write_text(online_content, encoding="utf-8")
    interior_html = BASE / "02_Editorial_and_Editable_DOCX" / "Motherhood_and_Social_Development_in_Africa_Master.html"
    complete_html = BUILD / "complete_proof.html"
    back = (ART / "Motherhood_and_Social_Development_in_Africa_Back_Cover.png").as_uri()
    complete = online_content.replace("</head>", "<style>.backcover{height:7.4in!important;break-before:page!important;break-after:auto!important;page-break-after:auto!important}</style></head>")
    complete = complete.replace("</body>", f'<section class="coverpage backcover"><img src="{back}" alt="Back cover"></section></body>')
    complete_html.write_text(complete, encoding="utf-8")

    interior_pdf = FINAL / "Motherhood_and_Social_Development_in_Africa_Print_Interior.pdf"
    online_pdf = FINAL / "Motherhood_and_Social_Development_in_Africa_Online.pdf"
    complete_pdf = FINAL / "Motherhood_and_Social_Development_in_Africa_Complete_Book.pdf"
    render_pdf(interior_html, interior_pdf)
    render_pdf(online_html, online_pdf)
    render_pdf(complete_html, complete_pdf)

    for pdf in (interior_pdf, online_pdf, complete_pdf):
        add_pdf_outlines(pdf, records)

    pages = pdf_page_count(interior_pdf)
    # Cream-stock estimate; final spine and bleed must follow the selected printer's template.
    spine = max(0.25, pages * 0.0025)
    svg_wrap = ART / "Motherhood_and_Social_Development_in_Africa_Full_Wrap.svg"
    make_editable_svg(svg_wrap, spine)
    wrap_script = ART / "assemble_wrap_preview.ps1"
    subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(wrap_script), "-PageCount", str(pages)], check=True, capture_output=True, text=True)
    shutil_target = FINAL / "Motherhood_and_Social_Development_in_Africa_Full_Wrap.png"
    shutil_target.write_bytes((ART / "Motherhood_and_Social_Development_in_Africa_Full_Wrap.png").read_bytes())
    svg_wrap = ART / "Motherhood_and_Social_Development_in_Africa_Full_Wrap.svg"
    make_editable_svg(svg_wrap, spine)
    wrap_script = ART / "assemble_wrap_preview.ps1"
    subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(wrap_script), "-PageCount", str(pages)], check=True, capture_output=True, text=True)
    shutil_target = FINAL / "Motherhood_and_Social_Development_in_Africa_Full_Wrap.png"
    shutil_target.write_bytes((ART / "Motherhood_and_Social_Development_in_Africa_Full_Wrap.png").read_bytes())
    wrap_html = BUILD / "print_wrap.html"
    make_wrap_html(wrap_html, spine)
    wrap_pdf = FINAL / "Motherhood_and_Social_Development_in_Africa_Print_Cover.pdf"
    render_pdf(wrap_html, wrap_pdf)

    mockup_html = BUILD / "mockup.html"
    make_mockup(mockup_html)
    mockup = FINAL / "Motherhood_and_Social_Development_in_Africa_3D_Mockup.png"
    chrome([f"--screenshot={mockup}", "--window-size=1200,900", "--hide-scrollbars", url(mockup_html)])

    print(f"Interior pages: {pages}; assumed cream-stock spine: {spine:.3f} in")
    for f in (interior_pdf, online_pdf, complete_pdf, wrap_pdf, mockup):
        print(f"{f.name}: {f.stat().st_size} bytes")


if __name__ == "__main__":
    main()
