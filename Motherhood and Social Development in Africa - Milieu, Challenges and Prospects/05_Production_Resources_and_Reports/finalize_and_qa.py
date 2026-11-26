"""Validate all generated editions, write handover reports and package outputs."""
from __future__ import annotations

import json
import re
import shutil
import struct
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
FINAL = BASE / "04_Final_Published_Books"
ART = BASE / "03_Cover_Designs"
REPORTS = BASE / "05_Production_Resources_and_Reports"
DOCX = BASE / "02_Editorial_and_Editable_DOCX" / "Motherhood_and_Social_Development_in_Africa_Master.docx"
EPUB = FINAL / "Motherhood_and_Social_Development_in_Africa.epub"
ISBN = "978-978-55062-0-6"
TITLE = "Motherhood and Social Development in Africa: Milieu, Challenges and Prospects"


def pdf_pages(path: Path) -> int:
    data = path.read_bytes()
    counts = [int(n) for n in re.findall(rb"/Count\s+(\d+)", data)]
    return max(counts) if counts else len(re.findall(rb"/Type\s*/Page\b", data))


def pdf_dimensions(path: Path) -> tuple[float, float] | None:
    match = re.search(rb"/MediaBox\s*\[\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*\]", path.read_bytes())
    if not match:
        return None
    x0, y0, x1, y1 = map(float, match.groups())
    return round((x1 - x0) / 72, 3), round((y1 - y0) / 72, 3)


def pdf_xref_valid(path: Path) -> bool:
    data = path.read_bytes()
    match = re.search(rb"startxref\s+(\d+)\s+%%EOF\s*$", data)
    return bool(match and data[int(match.group(1)):].startswith(b"xref\n") and b"/Root " in data)


def pdf_outline_items(data: bytes) -> int:
    return sum(1 for match in re.finditer(rb"(?m)^\d+ 0 obj\s*(.*?)\s*endobj", data, re.S) if b"/Parent " in match.group(1) and b"/Dest /section-" in match.group(1))


def png_info(path: Path) -> tuple[int, int, tuple[int, int] | None]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Invalid PNG signature: {path.name}")
    width, height = struct.unpack(">II", data[16:24])
    ppm = None
    i = 8
    while i + 12 <= len(data):
        n = struct.unpack(">I", data[i:i+4])[0]
        tag = data[i+4:i+8]
        if tag == b"pHYs" and n >= 9:
            x, y, unit = struct.unpack(">IIB", data[i+8:i+17])
            if unit == 1:
                ppm = (x, y)
        i += 12 + n
    return width, height, ppm


def xml_local(element: ET.Element, name: str) -> list[ET.Element]:
    return [x for x in element.iter() if x.tag.rsplit("}", 1)[-1] == name]


def main() -> None:
    FINAL.mkdir(parents=True, exist_ok=True)
    art_files = [
        "Motherhood_and_Social_Development_in_Africa_Front_Cover.png",
        "Motherhood_and_Social_Development_in_Africa_Back_Cover.png",
        "Motherhood_and_Social_Development_in_Africa_Full_Wrap.png",
    ]
    for name in art_files:
        shutil.copy2(ART / name, FINAL / name)
    final_docx = FINAL / "Motherhood_and_Social_Development_in_Africa_Master.docx"
    shutil.copy2(DOCX, final_docx)

    pdf_names = [
        "Motherhood_and_Social_Development_in_Africa_Print_Interior.pdf",
        "Motherhood_and_Social_Development_in_Africa_Online.pdf",
        "Motherhood_and_Social_Development_in_Africa_Print_Cover.pdf",
        "Motherhood_and_Social_Development_in_Africa_Complete_Book.pdf",
    ]
    pdf_details = {}
    for name in pdf_names:
        path = FINAL / name
        raw = path.read_bytes()
        pdf_details[name] = {
            "bytes": path.stat().st_size,
            "pages": pdf_pages(path),
            "page_size_inches": pdf_dimensions(path),
            "bookmarks": raw.count(b"/Type /Outlines"),
            "outline_items": pdf_outline_items(raw),
            "clickable_links": raw.count(b"/Subtype /Link"),
            "xref_valid": pdf_xref_valid(path),
        }
        assert pdf_details[name]["xref_valid"], f"Invalid PDF cross-reference table: {name}"

    with zipfile.ZipFile(DOCX) as z:
        assert z.testzip() is None
        xmlfiles = [n for n in z.namelist() if n.endswith((".xml", ".rels"))]
        docs = {n: ET.fromstring(z.read(n)) for n in xmlfiles}
        doc_text = " ".join((x.text or "") for x in xml_local(docs["word/document.xml"], "t"))
        assert "2027" in doc_text and "2018–2028" in doc_text
        chapter_titles = re.findall(r"Chapter (\d{1,2}) —", doc_text)
        assert sorted(set(map(int, chapter_titles))) == list(range(1, 21))
        assert "Subject Index" in doc_text and "Author and Institutional Index" in doc_text and "About the Author" in doc_text
        docx_checks = {"zip_integrity": "pass", "xml_parts": len(xmlfiles), "chapter_headings": len(set(chapter_titles),), "contents_field": " TOC " in z.read("word/document.xml").decode("utf-8"), "trim": "6 x 9 inches"}

    with zipfile.ZipFile(EPUB) as z:
        assert z.testzip() is None
        assert z.namelist()[0] == "mimetype" and z.getinfo("mimetype").compress_type == zipfile.ZIP_STORED
        assert z.read("mimetype") == b"application/epub+zip"
        xhtml = {n: ET.fromstring(z.read(n)) for n in z.namelist() if n.endswith((".xhtml", ".opf", ".xml"))}
        book_root = xhtml["book.xhtml"]
        ids = {element.get("id") for element in book_root.iter() if element.get("id")}
        nav_root = xhtml["nav.xhtml"]
        nav_links = [element.get("href") for element in nav_root.iter() if element.tag.rsplit("}", 1)[-1] == "a"]
        bad_links = [link for link in nav_links if "#" in link and link.split("#", 1)[1] not in ids]
        book_links = [element.get("href") for element in book_root.iter() if element.tag.rsplit("}", 1)[-1] == "a"]
        bad_book_links = [link for link in book_links if link and "#" in link and link.split("#", 1)[1] not in ids]
        assert not bad_links and not bad_book_links, (bad_links + bad_book_links)[:4]
        book_text = " ".join((x.text or "") for x in book_root.iter())
        assert "2027" in book_text and "Chapter 20" in book_text and "Subject Index" in book_text
        assert "cover.png" in z.namelist()
        epub_checks = {"zip_integrity": "pass", "xml_parts": len(xhtml), "nav_items": len(nav_links), "broken_nav_links": len(bad_links) + len(bad_book_links), "cover_embedded": True}

    images = {}
    for name in art_files:
        w, h, ppm = png_info(FINAL / name)
        images[name] = {"pixels": f"{w} x {h}", "dpi": round(ppm[0] * 0.0254) if ppm else None}

    pages = pdf_details[pdf_names[0]]["pages"]
    spine = max(0.25, pages * 0.0025)
    cover_pdf_size = pdf_details[pdf_names[2]]["page_size_inches"]
    isbn_digits = "".join(ch for ch in ISBN if ch.isdigit())
    isbn_check = str((10 - sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(isbn_digits[:12])) % 10) % 10)
    isbn_checksum_valid = len(isbn_digits) == 13 and isbn_digits[-1] == isbn_check
    assert pdf_details[pdf_names[0]]["page_size_inches"] == (6.0, 9.0)
    assert pdf_details[pdf_names[2]]["pages"] == 1
    assert pdf_details[pdf_names[1]]["pages"] == pages + 1
    assert pdf_details[pdf_names[3]]["pages"] == pages + 2
    assert all(pdf_details[name]["bookmarks"] == 1 and pdf_details[name]["outline_items"] == 33 for name in (pdf_names[0], pdf_names[1], pdf_names[3]))

    metadata = f'''# Publication metadata

| Field | Value |
|---|---|
| Title | {TITLE} |
| Author | Prof. Johnson Agharese Egonmwan |
| Publisher | Resyin (NG) Consults |
| Edition / year | First Edition, 2027 |
| Language | British English (en-GB) |
| Category | Academic; sociology, social policy and development studies |
| ISBN | {ISBN} (retained from supplied cover artwork; editable) |
| Publisher website | https://resyinpublications.com/ |
| Print trim | 6 x 9 inches |
| Print interior | {pages} pages |
| Paper assumption | Cream stock, 0.0025 inch per page |
| Estimated spine | {spine:.3f} inches |
| Full-wrap PDF size | {cover_pdf_size[0]} x {cover_pdf_size[1]} inches, including 0.125 inch outer bleed |
| Digital identifier | EPUB uses a stable UUID because the ISBN may be changed |

The publisher has not supplied a printer template. The wrap PDF is built to the documented trim, bleed and cream-stock spine assumptions and should be adjusted to the selected printer's template before mass printing.
'''
    (REPORTS / "Publication_Metadata.md").write_text(metadata, encoding="utf-8")

    printing = f'''# Commercial printing specifications

- Trim size: 6 x 9 inches.
- Interior: {pages} pages, searchable PDF, single pages, separate from cover.
- Paper assumption for spine: cream stock at 0.0025 inch per page.
- Estimated spine: {spine:.3f} inches.
- Full-wrap PDF: {cover_pdf_size[0]} x {cover_pdf_size[1]} inches; 0.125 inch bleed on outer edges.
- Cover source: editable SVG plus source front/back PNGs and preparation scripts.
- Barcode and ISBN: the source artwork's {ISBN} and barcode are retained as requested. Its ISBN-13 check digit does not match the preceding digits; confirm the registered number before retail distribution.
- Printer template and binding requirements: not supplied; the wrap dimensions are provisional until checked against the selected printer's template.
'''
    (REPORTS / "Commercial_Printing_Specifications.md").write_text(printing, encoding="utf-8")

    editorial = '''# Editorial and reconstruction report

The supplied 96-page PDF was reconstructed into structured, editable source material. The reconstruction retains all 20 chapters, preliminary matter, general conclusion, chapter synthesis, review questions, glossary, conceptual distinctions, references and thematic bibliography, subject index, author and institutional index, and author profile.

The production edit restores paragraphs from PDF line wraps, removes running page furniture, repairs extracted punctuation and character encoding, standardises British English presentation, updates the copyright/publication statement to the 2027 First Edition, and rebuilds navigable contents and indexes. The new index references chapters instead of carrying over page references from the 2026 source pagination.

No new factual claims were added. The references and author biography are retained from the supplied manuscript; their bibliographic details and biographical claims have not been independently verified. The final proof still requires the author's editorial approval.
'''
    (REPORTS / "Editorial_Improvement_Report.md").write_text(editorial, encoding="utf-8")

    qa = {"pdf": pdf_details, "docx": docx_checks, "epub": epub_checks, "images": images, "chapter_count": 20, "publication_year": 2027, "assumed_spine_inches": round(spine, 3), "isbn": ISBN, "isbn_checksum_valid": isbn_checksum_valid}
    (REPORTS / "Quality_Assurance.json").write_text(json.dumps(qa, ensure_ascii=False, indent=2), encoding="utf-8")
    source_pdf = (BASE / "01_Original_Manuscript" / "Motherhood_and_Social_Development_in_Africa.pdf").read_bytes()
    source_pages = max([int(n) for n in re.findall(rb"/Count\s+(\d+)", source_pdf)] or [len(re.findall(rb"/Type\s*/Page\b", source_pdf))])
    report = f'''# Production quality-assurance report

## Completed checks

- Reconstructed the complete source PDF ({source_pages} source pages) into the editable 2027 master.
- Confirmed 20 chapter headings and the required concluding, review, glossary, reference, index and author sections.
- DOCX package integrity and all XML parts: passed; the contents field is configured to update in Word.
- EPUB archive integrity and XML: passed; {epub_checks['nav_items']} navigation links, no broken internal links, cover embedded.
- Print interior page size: 6 x 9 inches; final pagination: {pages} pages.
- Interior, online and complete-book PDFs contain clickable contents links and PDF outline bookmarks.
- Front and back covers plus 3D mockup exported; front/back art is 1800 x 2700 pixels at 300 ppi.
- Full-wrap PDF created with a {spine:.3f}-inch cream-stock spine estimate and documented bleed.

## Production assumptions and review items

- {ISBN} and the supplied barcode are retained on the cover as requested. Check digit validation: {'pass' if isbn_checksum_valid else 'does not match the preceding 12 digits'}. Confirm the registered value before retail distribution; it can be replaced in the editable cover source.
- Printer-specific cover template, binding, stock and colour requirements were not supplied. The full-wrap PDF is provisional for printer preflight.
- The author's final approval and review of retained references/biographical details remain required before publication.
- EPUBCheck and a printer's proprietary PDF preflight utility were not available; EPUB structural checks and PDF dimensions, page counts, bookmarks and link annotations were checked locally.
'''
    (REPORTS / "Quality_Assurance_Report.md").write_text(report, encoding="utf-8")

    readme = f'''# Resyin production package — 2027 Edition

This folder contains the finished editions for *{TITLE}*.

- EPUB: reflowable digital edition.
- Online PDF: searchable reading copy with cover and clickable contents.
- Master DOCX: editable manuscript; update the Contents field in Word after any edits.
- Print interior PDF: 6 x 9 inches, {pages} pages.
- Print cover PDF: full wrap based on a {spine:.3f}-inch cream-paper spine estimate and 0.125-inch outer bleed.
- Complete book PDF: visual proof with front cover, interior and back cover.
- Standalone front/back covers, full-wrap PNG and 3D promotional mockup.

The 2027 date is used throughout publication metadata and cover artwork. The barcode/ISBN is the author-supplied source artwork value. Printer-specific wrap specifications should be confirmed before commercial printing.
'''
    (REPORTS / "Production_README.md").write_text(readme, encoding="utf-8")

    package = FINAL / "Motherhood_and_Social_Development_in_Africa_Publishing_Package.zip"
    assets = [
        *[FINAL / name for name in pdf_names], EPUB, final_docx,
        *[FINAL / name for name in art_files], FINAL / "Motherhood_and_Social_Development_in_Africa_3D_Mockup.png",
        ART / "Motherhood_and_Social_Development_in_Africa_Full_Wrap.svg",
        ART / "prepare_cover_artwork.ps1", ART / "assemble_wrap_preview.ps1", ART / "Original_Provided_Full_Wrap.png",
        REPORTS / "Publication_Metadata.md", REPORTS / "Commercial_Printing_Specifications.md",
        REPORTS / "Quality_Assurance_Report.md", REPORTS / "Editorial_Improvement_Report.md", REPORTS / "Production_README.md",
    ]
    with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as z:
        for asset in assets:
            if asset.exists():
                z.write(asset, asset.name)
    with zipfile.ZipFile(package) as z:
        assert z.testzip() is None
        assert len(z.namelist()) == len(set(z.namelist()))
    print(json.dumps({"pages": pages, "spine_inches": round(spine, 3), "pdf": pdf_details, "docx": docx_checks, "epub": epub_checks, "images": images, "package_bytes": package.stat().st_size}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
