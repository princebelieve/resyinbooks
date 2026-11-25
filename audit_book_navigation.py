"""Audit TOC labels, bookmarks, link destinations and index fields in the three books."""
from __future__ import annotations

from collections import Counter
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
import posixpath
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
import json

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "Serenity and Tranquillity" / "Codex_Working_Files" / ".python_libs"))
import pymupdf as fitz  # noqa: E402

BOOKS = {
    "Serenity and Tranquillity": {
        "pdfs": ["Serenity_and_Tranquillity_Print_Interior_A5_Indexed.pdf", "Serenity_and_Tranquillity_Digital_Readable_Indexed.pdf", "Serenity_and_Tranquillity_Hardcopy_A5_2up_Indexed.pdf"],
        "docx": "Serenity_and_Tranquillity_Interior_Edit_Indexed.docx", "epub": "Serenity_and_Tranquillity.epub",
    },
    "Givers and Takers in Africa": {
        "pdfs": ["Givers_and_Takers_in_Africa_Print_Interior_A5_Indexed.pdf", "Givers_and_Takers_in_Africa_Digital_Readable_Indexed.pdf", "Givers_and_Takers_in_Africa_Hardcopy_A5_2up_Indexed.pdf"],
        "docx": "Givers_and_Takers_in_Africa_Manuscript_Edit_Indexed.docx", "epub": "Givers_and_Takers_in_Africa.epub",
    },
    "My First Book of Healthy Living": {
        "pdfs": ["My_First_Book_of_Healthy_Living_Print_Interior_A5.pdf", "My_First_Book_of_Healthy_Living_Digital_Readable_A4.pdf", "My_First_Book_of_Healthy_Living_Hardcopy_A5_2up.pdf"],
        "docx": "My_First_Book_of_Healthy_Living_Editable_Manuscript.docx", "epub": "My_First_Book_of_Healthy_Living.epub",
    },
}

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
OPF = "http://www.idpf.org/2007/opf"
XHTML = "http://www.w3.org/1999/xhtml"


def pdf_audit(path: Path) -> dict:
    doc = fitz.open(path)
    outline = doc.get_toc()
    links = [link for page in doc for link in page.get_links()]
    goto = [link for link in links if link.get("kind") == fitz.LINK_GOTO]
    bad_dest = [link for link in goto if not 0 <= link.get("page", -1) < len(doc)]
    contents = []
    for page_no, page in enumerate(doc):
        txt = page.get_text()
        if "CONTENTS" in txt.upper() or "TABLE OF CONTENTS" in txt.upper():
            contents.append({"page": page_no + 1, "text": txt[:9000]})
    index_pages = [i + 1 for i, p in enumerate(doc) if re.search(r"SUBJECT\s+INDEX", p.get_text(), re.I)]
    return {
        "file": path.name, "pages": len(doc), "outline_entries": len(outline),
        "chapter_outline": [[item[1], item[2]] for item in outline if re.search(r"chapter\s+(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|\d+)", item[1], re.I)],
        "link_count": len(links), "internal_link_count": len(goto), "bad_internal_destinations": len(bad_dest),
        "unresolved_link_targets": sum(1 for l in links if l.get("kind") not in (fitz.LINK_GOTO, fitz.LINK_URI, fitz.LINK_NAMED, fitz.LINK_LAUNCH)),
        "index_pages": index_pages, "contents_pages": contents,
    }


def docx_audit(path: Path) -> dict:
    with zipfile.ZipFile(path) as z:
        xml = ET.fromstring(z.read("word/document.xml"))
        rel_xml = ET.fromstring(z.read("word/_rels/document.xml.rels")) if "word/_rels/document.xml.rels" in z.namelist() else None
        settings = z.read("word/settings.xml").decode("utf-8", "replace") if "word/settings.xml" in z.namelist() else ""
    ns = {"w": W, "r": R}
    bookmarks = {b.get(f"{{{W}}}name") for b in xml.findall(".//w:bookmarkStart", ns)}
    anchors = [h.get("anchor") for h in xml.findall(".//w:hyperlink", ns) if h.get("anchor")]
    rel_ids = {r.get("Id") for r in rel_xml} if rel_xml is not None else set()
    rel_refs = [h.get(f"{{{R}}}id") for h in xml.findall(".//w:hyperlink", ns) if h.get(f"{{{R}}}id")]
    text = "\n".join(t.text or "" for t in xml.findall(".//w:t", ns))
    instr = [e.text or "" for e in xml.findall(".//w:instrText", ns)]
    simple_instr = [e.get(f"{{{W}}}instr", "") for e in xml.findall(".//w:fldSimple", ns)]
    styles = Counter((p.find("w:pPr/w:pStyle", ns).get(f"{{{W}}}val") if p.find("w:pPr/w:pStyle", ns) is not None else "Normal") for p in xml.findall(".//w:body/w:p", ns))
    return {
        "file": path.name, "TOC_fields": [x for x in instr + simple_instr if re.search(r"\bTOC\b", x)],
        "PAGEREF_field_count": sum(bool(re.search(r"PAGEREF", x, re.I)) for x in instr + simple_instr),
        "cached_page_one_count": len(re.findall(r"<w:t(?: [^>]*)?>1</w:t>", ET.tostring(xml, encoding="unicode"))),
        "INDEX_field_count": sum(bool(re.search(r"\bINDEX\b", x, re.I)) for x in instr + simple_instr),
        "XE_marker_count": sum(bool(re.search(r"\bXE\b", x, re.I)) for x in instr),
        "bookmark_count": len(bookmarks), "hyperlink_anchor_count": len(anchors),
        "unresolved_bookmark_anchors": sorted(set(anchors) - bookmarks),
        "broken_relationship_ids": sorted(set(rel_refs) - rel_ids), "paragraph_styles": dict(styles),
        "chapter_heading_texts": [line for line in text.splitlines() if re.match(r"^(?:CHAPTER\s+|Chapter\s+\d+)", line, re.I)],
        "update_fields_on_open": bool(re.search(r"<w:updateFields[^>]*w:val=\"(?:true|1)\"", settings)),
    }


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.hrefs: list[str] = []
        self.headings: list[tuple[str, str]] = []
        self._heading = None
        self._heading_text = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.append(a["id"])
        if tag == "a" and a.get("href"):
            self.hrefs.append(a["href"])
        if tag in {"h1", "h2", "h3"}:
            self._heading = (tag, a.get("id", ""))
            self._heading_text = []

    def handle_data(self, data):
        if self._heading:
            self._heading_text.append(data)

    def handle_endtag(self, tag):
        if self._heading and tag == self._heading[0]:
            self.headings.append((self._heading[0], " ".join("".join(self._heading_text).split())))
            self._heading = None


def epub_audit(path: Path) -> dict:
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        xhtmls = {n: LinkParser() for n in names if n.lower().endswith((".xhtml", ".html", ".htm"))}
        for name, parser in xhtmls.items():
            parser.feed(z.read(name).decode("utf-8", "replace"))
        missing = []
        for source, parser in xhtmls.items():
            for href in parser.hrefs:
                if href.startswith(("http:", "https:", "mailto:", "tel:", "data:")):
                    continue
                target, _, frag = href.partition("#")
                target_name = posixpath.normpath(posixpath.join(posixpath.dirname(source), target)) if target else source
                if target_name not in names:
                    missing.append(f"{source} -> missing {target_name}")
                elif frag and target_name in xhtmls and frag not in xhtmls[target_name].ids:
                    missing.append(f"{source} -> missing #{frag} in {target_name}")
        id_dupes = {n: [i for i, c in Counter(p.ids).items() if c > 1] for n, p in xhtmls.items() if len(p.ids) != len(set(p.ids))}
        opf_name = next((n for n in names if n.endswith(".opf")), None)
        spine_missing = []
        nav_hrefs = []
        if opf_name:
            opf = ET.fromstring(z.read(opf_name))
            base = posixpath.dirname(opf_name)
            manifest = {e.get("id"): e.get("href") for e in opf.findall(f".//{{{OPF}}}item")}
            for ref in opf.findall(f".//{{{OPF}}}itemref"):
                href = manifest.get(ref.get("idref"), "")
                if posixpath.normpath(posixpath.join(base, href)) not in names:
                    spine_missing.append(ref.get("idref"))
            nav_item = next((e for e in opf.findall(f".//{{{OPF}}}item") if "nav" in e.get("properties", "").split()), None)
            if nav_item:
                nav_file = posixpath.normpath(posixpath.join(base, nav_item.get("href", "")))
                nav_hrefs = xhtmls.get(nav_file, LinkParser()).hrefs
        return {"file": path.name, "xhtml_count": len(xhtmls), "nav_entry_count": len(nav_hrefs), "unresolved_links": missing, "duplicate_ids": id_dupes, "broken_spine_items": spine_missing}


class PlainHTML(HTMLParser):
    def __init__(self):
        super().__init__(); self.ids=[]; self.links=[]; self.headings=[]; self.h=None; self.htext=[]
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if a.get("id"): self.ids.append(a["id"])
        if tag=='a' and a.get("href"): self.links.append(a["href"])
        if tag in {'h1','h2','h3'}: self.h=tag; self.htext=[]
    def handle_data(self,data):
        if self.h: self.htext.append(data)
    def handle_endtag(self,tag):
        if self.h==tag: self.headings.append((tag,' '.join(''.join(self.htext).split()))); self.h=None


def main():
    report = {}
    for title, config in BOOKS.items():
        project = ROOT / title
        report[title] = {
            "word": docx_audit(project / "For_Professor" / config["docx"]),
            "epub": epub_audit(project / "For_Professor" / config["epub"]),
            "pdfs": [pdf_audit(project / "For_Professor" / name) for name in config["pdfs"]],
        }
        if title == "My First Book of Healthy Living":
            html_path = project / "Codex_Working_Files" / "Working_Manuscript" / "Healthy_Living_Final_Book.html"
            parser = PlainHTML(); parser.feed(html_path.read_text(encoding="utf-8"))
            report[title]["source_html"] = {"file": html_path.name, "duplicate_ids": [x for x,c in Counter(parser.ids).items() if c > 1], "internal_links": len([x for x in parser.links if x.startswith("#")]), "heading_texts": [h[1] for h in parser.headings if h[0] == "h1"]}
    out = ROOT / "Book_Navigation_Numbering_Audit.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(out)
    for title, data in report.items():
        print("\n" + title)
        print(" Word:", {k:v for k,v in data["word"].items() if k in {"PAGEREF_field_count","INDEX_field_count","XE_marker_count","bookmark_count","hyperlink_anchor_count","unresolved_bookmark_anchors","chapter_heading_texts"}})
        print(" EPUB:", {k:v for k,v in data["epub"].items() if k not in {"file"}})
        for pdf in data["pdfs"]:
            print(" PDF:",pdf["file"],"pages",pdf["pages"],"links",pdf["link_count"],"bad targets",pdf["bad_internal_destinations"],"TOC pages",[x["page"] for x in pdf["contents_pages"]],"index",pdf["index_pages"])
    return report


if __name__ == "__main__":
    main()
