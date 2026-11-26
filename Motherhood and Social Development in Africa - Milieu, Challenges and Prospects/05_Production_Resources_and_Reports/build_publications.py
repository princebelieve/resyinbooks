"""Build the 2027 editable manuscript, HTML source, and reflowable EPUB."""
from __future__ import annotations

import html
import json
import re
import uuid
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
EXTRACT = BASE / "02_Editorial_and_Editable_DOCX" / "Source_Extracted_Page_By_Page.txt"
DOCX = BASE / "02_Editorial_and_Editable_DOCX" / "Motherhood_and_Social_Development_in_Africa_Master.docx"
HTML = BASE / "05_Production_Resources_and_Reports" / "book.html"
EPUB = BASE / "04_Final_Published_Books" / "Motherhood_and_Social_Development_in_Africa.epub"
FINAL = BASE / "04_Final_Published_Books"
TITLE = "Motherhood and Social Development in Africa"
SUBTITLE = "Milieu, Challenges and Prospects"
AUTHOR = "Prof. Johnson Agharese Egonmwan"


def pages_from_text(text: str) -> list[tuple[int, list[str]]]:
    pages = []
    for match in re.finditer(r"===== PAGE (\d+) =====\n(.*?)(?=\n===== PAGE |\Z)", text, re.S):
        n = int(match.group(1))
        lines = [re.sub(r"\s+", " ", x).strip() for x in match.group(2).splitlines()]
        lines = [x for x in lines if x and not re.fullmatch(r"\d+", x)]
        if lines and lines[0].upper() == "MOTHERHOOD AND SOCIAL DEVELOPMENT IN AFRICA":
            lines.pop(0)
        pages.append((n, lines))
    return pages


def is_heading(line: str) -> bool:
    if line in {"Introduction", "Conclusion", "Selected Bibliography by Theme", "Questions", "Discussion Questions"}:
        return True
    if re.match(r"^(?:[A-Z][A-Za-z’'&(),:/– -]{1,75})$", line) and len(line) < 76 and not re.search(r"[.!?;]$", line):
        return len(line.split()) <= 9 and not line.endswith(":")
    return False


def collect() -> list[dict[str, str]]:
    pages = pages_from_text(EXTRACT.read_text(encoding="utf-8"))
    p = {n: lines for n, lines in pages}
    records: list[dict[str, str]] = [
        {"type": "title", "text": TITLE}, {"type": "subtitle", "text": SUBTITLE},
        {"type": "author", "text": AUTHOR}, {"type": "publisher", "text": "Resyin (NG) Consults · 2027 Edition"},
        {"type": "pagebreak", "text": ""},
        {"type": "h1", "text": "Copyright and publication details"},
        {"type": "p", "text": "© 2027 Prof. Johnson Agharese Egonmwan. All rights reserved."},
        {"type": "p", "text": "No part of this publication may be reproduced, stored in a retrieval system, or transmitted in any form or by any means without prior written permission of the copyright owner, except for brief quotations used for purposes of review, scholarship or criticism."},
        {"type": "p", "text": "Published by Resyin (NG) Consults, Benin City, Edo State, Nigeria."},
        {"type": "p", "text": "First Edition, 2027."},
    ]
    for page_no, heading in ((3, "Dedication"), (4, "Acknowledgements"), (5, "Preface")):
        lines = p.get(page_no, [])
        if lines and lines[0].casefold() == heading.casefold():
            lines = lines[1:]
        records.append({"type": "pagebreak", "text": ""})
        records.append({"type": "h1", "text": heading})
        records.extend({"type": "p", "text": x} for x in lines)
    records.append({"type": "pagebreak", "text": ""})
    records.append({"type": "h1", "text": "Contents"})
    # Navigation is generated from actual headings below; it carries no stale source page numbers.
    chapters: dict[int, list[str]] = {}
    active_chapter: int | None = None
    for n in range(7, 90):
        lines = p.get(n, [])
        if not lines:
            continue
        i = 0
        while i < len(lines):
            line = lines[i]
            if line.startswith("CHAPTER "):
                title = lines[i + 1] if i + 1 < len(lines) else ""
                chapter_no = int(re.search(r"\d+", line).group())
                records.append({"type": "h1", "text": f"{line.title()} — {title}".strip(" —")})
                chapters[chapter_no] = [title]
                active_chapter = chapter_no
                i += 2
                continue
            if line in {"General Conclusion", "Final Synthesis of the Twenty Chapters", "Chapter Review Questions", "Glossary of Key Terms", "Selected Conceptual Distinctions", "References and Bibliography", "Subject Index", "Author and Institutional Index", "About the Author", "Selected Bibliography by Theme"}:
                records.append({"type": "h1" if line != "Selected Bibliography by Theme" else "h2", "text": line})
                if line == "General Conclusion":
                    active_chapter = None
                i += 1
                continue
            # A plain subheading is short and does not read like a sentence.
            if is_heading(line):
                records.append({"type": "h2", "text": line})
            else:
                records.append({"type": "p", "text": line})
                if active_chapter is not None:
                    chapters[active_chapter].append(line)
            i += 1
    # Rebuild indexes with references to chapters instead of the source PDF's stale page numbers.
    subject_terms: set[str] = set()
    for n in range(90, 94):
        for line in p.get(n, []):
            if re.fullmatch(r"[A-Z]", line):
                continue
            term = re.split(r",\s*\d", line, maxsplit=1)[0].strip()
            if term and term not in {"Subject Index"} and len(term) > 1:
                subject_terms.add(term.rstrip(".,;"))
    author_terms: list[str] = []
    for line in p.get(94, [])[2:]:
        term = re.sub(r",\s*\d+$", "", line).strip().rstrip(".,")
        if term and term != "Page references in this index identify authors and organisations in the reference list.":
            author_terms.append(term)
    records.extend([
        {"type": "pagebreak", "text": ""}, {"type": "h1", "text": "Subject Index"},
        {"type": "p", "text": "References identify chapters in this edition; page references are omitted because pagination varies between formats."},
    ])
    for term in sorted(subject_terms, key=str.casefold):
        matches = [str(n) for n, chunks in chapters.items() if any(term.casefold() in chunk.casefold() for chunk in chunks)]
        records.append({"type": "p", "text": f"{term} — Chapters {', '.join(matches) if matches else 'see relevant chapter headings'}"})
    records.extend([
        {"type": "pagebreak", "text": ""}, {"type": "h1", "text": "Author and Institutional Index"},
        {"type": "p", "text": "Names and organisations listed below are included in the References and Bibliography."},
    ])
    records.extend({"type": "p", "text": term + " — References and Bibliography"} for term in author_terms)
    author_profile = p.get(95, [])
    if author_profile and author_profile[0] == "About the Author":
        author_profile = author_profile[1:]
    records.extend([{"type": "pagebreak", "text": ""}, {"type": "h1", "text": "About the Author"}])
    records.extend({"type": "p", "text": line} for line in author_profile)
    # Correct a source extraction glyph substitution in the African Union strategy date.
    for record in records:
        record["text"] = record["text"].replace("2018©2028", "2018–2028")
    return records


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def html_document(records: list[dict[str, str]], include_cover: bool = False) -> str:
    body: list[str] = []
    toc: list[str] = []
    for index, rec in enumerate(records):
        if rec["type"] == "h1" and rec["text"] != "Contents":
            toc.append(f'<li><a href="#section-{index}">{esc(rec["text"])}</a></li>')
    toc_html = '<nav class="contents"><h1>Contents</h1><ol>' + "".join(toc) + "</ol></nav>"
    for index, rec in enumerate(records):
        typ, text = rec["type"], rec["text"]
        if typ == "pagebreak":
            body.append('<div class="pagebreak"></div>')
        elif typ == "title":
            body.append(f'<section class="titlepage"><p class="imprint">RESYIN (NG) CONSULTS · 2027 EDITION</p><h1>{esc(text)}</h1>')
        elif typ == "subtitle":
            body.append(f'<p class="subtitle">{esc(text)}</p>')
        elif typ == "author":
            body.append(f'<p class="author">{esc(text)}</p></section>')
        elif typ == "publisher":
            continue
        elif typ == "h1":
            if text == "Contents":
                body.append(toc_html)
                continue
            anchor = f"section-{index}"
            body.append(f'<h1 id="{anchor}" class="major">{esc(text)}</h1>')
        elif typ == "h2":
            body.append(f'<h2>{esc(text)}</h2>')
        else:
            body.append(f'<p>{esc(text)}</p>')
    cover = '<section class="coverpage"><img src="Motherhood_and_Social_Development_in_Africa_Front_Cover.png" alt="Front cover"></section>' if include_cover else ""
    css = """@page{size:6in 9in;margin:.72in .68in .68in;@bottom-center{content:counter(page);font:9pt Georgia;color:#586257}}*{box-sizing:border-box}body{font-family:Georgia,'Times New Roman',serif;font-size:10.5pt;line-height:1.48;color:#182d20;margin:0}p{margin:0 0 .78em;text-align:justify;orphans:2;widows:2}h1,h2{font-family:Georgia,serif;line-height:1.2;break-after:avoid;color:#0b3924}h1{font-size:20pt;margin:1.4em 0 .7em;border-bottom:1px solid #d39d24;padding-bottom:.18em}.major{break-before:page}h2{font-size:13pt;margin:1.2em 0 .45em;color:#25533b}.titlepage{height:7.55in;display:flex;flex-direction:column;justify-content:center;text-align:center;break-after:page}.titlepage h1{font-size:29pt;text-align:center;border:0;margin:.35em 0;color:#0b3924}.imprint{font:bold 10pt Arial,sans-serif;letter-spacing:.15em;text-align:center;color:#a27314}.subtitle{text-align:center;font-size:16pt;color:#713018;margin:0 0 2.2em}.author{text-align:center;font:bold 12pt Georgia;color:#172c20}.pagebreak{break-before:page}.contents{break-after:page}.contents ol{padding-left:1.5em}.contents li{margin:.45em 0}.contents a{color:#163b27;text-decoration:none}.coverpage{height:7.55in;break-after:page;text-align:center}.coverpage img{height:100%;max-width:100%;object-fit:contain}a{color:#174b32}"""
    return '<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><title>'+esc(TITLE)+" — 2027 Edition</title><meta name=\"author\" content=\""+esc(AUTHOR)+"\"><meta name=\"publisher\" content=\"Resyin (NG) Consults\"><meta name=\"date\" content=\"2027\"><style>"+css+"</style></head><body>"+cover+toc_html+"".join(body)+"</body></html>"


def run_html() -> tuple[list[dict[str, str]], str]:
    records = collect()
    text = html_document(records)
    HTML.write_text(text, encoding="utf-8")
    (BASE / "02_Editorial_and_Editable_DOCX" / "Motherhood_and_Social_Development_in_Africa_Master.html").write_text(text, encoding="utf-8")
    (BASE / "02_Editorial_and_Editable_DOCX" / "Motherhood_and_Social_Development_in_Africa_Master.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    return records, text


def xml_escape(value: str) -> str:
    return html.escape(value, quote=True)


def word_paragraph(rec: dict[str, str]) -> str:
    typ, text = rec["type"], rec["text"]
    if typ == "pagebreak":
        return '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'
    if typ == "h1" and text == "Contents":
        return '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Contents</w:t></w:r></w:p><w:p><w:fldSimple w:instr=" TOC \\o &quot;1-2&quot; \\h \\z \\u "><w:r><w:t>In Word, update this field to build the contents list.</w:t></w:r></w:fldSimple></w:p>'
    style = {"h1": "Heading1", "h2": "Heading2", "title": "Title", "subtitle": "Subtitle", "author": "Subtitle", "publisher": "Subtitle"}.get(typ, "Normal")
    alignment = '<w:jc w:val="center"/>' if typ in {"title", "subtitle", "author", "publisher"} else ""
    page_before = '<w:pageBreakBefore/>' if typ == "h1" and text != "Contents" else ""
    runprops = '<w:rPr><w:color w:val="0B3924"/><w:sz w:val="56"/></w:rPr>' if typ == "title" else ""
    ppr = f'<w:pPr><w:pStyle w:val="{style}"/>{alignment}{page_before}</w:pPr>'
    return f'<w:p>{ppr}<w:r>{runprops}<w:t xml:space="preserve">{xml_escape(text)}</w:t></w:r></w:p>'


def build_docx(records: list[dict[str, str]]) -> None:
    body = ''.join(word_paragraph(r) for r in records)
    document = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><w:body>{body}<w:sectPr><w:footerReference w:type="default" r:id="rId2"/><w:pgSz w:w="8640" w:h="12960"/><w:pgMar w:top="1037" w:right="979" w:bottom="979" w:left="979" w:header="500" w:footer="500" w:gutter="100"/></w:sectPr></w:body></w:document>'''
    styles = '''<?xml version="1.0" encoding="UTF-8"?><w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Georgia" w:hAnsi="Georgia"/><w:sz w:val="21"/><w:lang w:val="en-GB"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="150" w:line="360" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style><w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:pPr><w:jc w:val="center"/></w:pPr></w:style><w:style w:type="paragraph" w:styleId="Subtitle"><w:name w:val="Subtitle"/><w:pPr><w:jc w:val="center"/></w:pPr></w:style><w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:spacing w:before="300" w:after="160"/></w:pPr><w:rPr><w:b/><w:color w:val="0B3924"/><w:sz w:val="34"/></w:rPr></w:style><w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:spacing w:before="240" w:after="100"/></w:pPr><w:rPr><w:b/><w:color w:val="25533B"/><w:sz w:val="25"/></w:rPr></w:style></w:styles>'''
    footer = '''<?xml version="1.0" encoding="UTF-8"?><w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:fldSimple w:instr=" PAGE "><w:r><w:t>1</w:t></w:r></w:fldSimple></w:p></w:ftr>'''
    types = '''<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/><Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/><Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/></Types>'''
    rels = '''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/><Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" Target="settings.xml"/></Relationships>'''
    rootrels = '''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>'''
    settings = '''<?xml version="1.0" encoding="UTF-8"?><w:settings xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:updateFields w:val="true"/></w:settings>'''
    core = f'''<?xml version="1.0" encoding="UTF-8"?><cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>{xml_escape(TITLE)}: {xml_escape(SUBTITLE)} (2027 Edition)</dc:title><dc:creator>{xml_escape(AUTHOR)}</dc:creator><dc:publisher>Resyin (NG) Consults</dc:publisher><dc:language>en-GB</dc:language></cp:coreProperties>'''
    with zipfile.ZipFile(DOCX, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in {"[Content_Types].xml": types, "_rels/.rels": rootrels, "word/document.xml": document, "word/styles.xml": styles, "word/footer1.xml": footer, "word/settings.xml": settings, "word/_rels/document.xml.rels": rels, "docProps/core.xml": core}.items():
            z.writestr(name, data)


def build_epub(records: list[dict[str, str]]) -> None:
    xhtml = html_document(records, include_cover=True).replace("<!doctype html>", '<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE html>')
    xhtml = xhtml.replace('<html lang="en-GB">', '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="en-GB" xml:lang="en-GB">')
    xhtml = xhtml.replace("Motherhood_and_Social_Development_in_Africa_Front_Cover.png", "cover.png")
    xhtml = re.sub(r"<meta\b([^>]*?)(?<!/)>", r"<meta\1/>", xhtml)
    xhtml = re.sub(r"<img\b([^>]*?)(?<!/)>", r"<img\1/>", xhtml)
    css = re.search(r"<style>(.*?)</style>", xhtml, re.S).group(1)
    xhtml = re.sub(r"<style>.*?</style>", '<link rel="stylesheet" type="text/css" href="style.css"/>', xhtml, flags=re.S)
    navitems = ''.join(f'<li><a href="book.xhtml#section-{i}">{xml_escape(r["text"])}</a></li>' for i, r in enumerate(records) if r["type"] == "h1" and r["text"] != "Contents")
    nav = '<?xml version="1.0" encoding="UTF-8"?><html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="en-GB" xml:lang="en-GB"><head><title>Contents</title><meta charset="utf-8"/></head><body><nav epub:type="toc" id="toc"><h1>Contents</h1><ol>'+navitems+'</ol></nav></body></html>'
    uid = "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, "https://resyinpublications.com/2027/motherhood-social-development"))
    opf = f'''<?xml version="1.0" encoding="UTF-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="en-GB"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="bookid">{uid}</dc:identifier><dc:title>{xml_escape(TITLE)}: {xml_escape(SUBTITLE)}</dc:title><dc:creator>{xml_escape(AUTHOR)}</dc:creator><dc:publisher>Resyin (NG) Consults</dc:publisher><dc:date>2027</dc:date><dc:language>en-GB</dc:language><meta property="dcterms:modified">2026-11-25T00:00:00Z</meta></metadata><manifest><item id="book" href="book.xhtml" media-type="application/xhtml+xml"/><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/><item id="css" href="style.css" media-type="text/css"/><item id="cover" href="cover.png" media-type="image/png" properties="cover-image"/></manifest><spine><itemref idref="nav"/><itemref idref="book"/></spine></package>'''
    container = '<?xml version="1.0" encoding="UTF-8"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="package.opf" media-type="application/oebps-package+xml"/></rootfiles></container>'
    cover = BASE / "03_Cover_Designs" / "Motherhood_and_Social_Development_in_Africa_Front_Cover.png"
    with zipfile.ZipFile(EPUB, "w") as z:
        z.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", container)
        z.writestr("package.opf", opf)
        z.writestr("nav.xhtml", nav)
        z.writestr("book.xhtml", xhtml)
        z.writestr("style.css", css)
        if cover.exists():
            z.write(cover, "cover.png")


if __name__ == "__main__":
    records, _ = run_html()
    build_docx(records)
    build_epub(records)
    print(f"Built structured source with {len(records)} blocks; chapter headings: {sum(r['type']=='h1' and r['text'].startswith('Chapter ') for r in records)}")
