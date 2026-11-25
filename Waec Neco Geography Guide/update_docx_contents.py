"""Add the checked print-page locators to the editable DOCX contents page."""
from __future__ import annotations
import json, re, sys, zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

from finalize_manuscript import preserve_ignorable_bindings

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
ET.register_namespace("w", W)


def q(local: str) -> str:
    return f"{{{W}}}{local}"


def text_of(paragraph: ET.Element) -> str:
    return "".join(node.text or "" for node in paragraph.findall(".//" + q("t"))).strip()


def set_text_with_page(paragraph: ET.Element, label: str, page: int) -> None:
    ppr = paragraph.find(q("pPr"))
    if ppr is None:
        ppr = ET.Element(q("pPr"))
        paragraph.insert(0, ppr)
    style = ppr.find(q("pStyle"))
    if style is None:
        style = ET.SubElement(ppr, q("pStyle"))
    style.set(q("val"), "Normal")
    num = ppr.find(q("numPr"))
    if num is not None:
        ppr.remove(num)
    tabs = ppr.find(q("tabs"))
    if tabs is not None:
        ppr.remove(tabs)
    tabs = ET.SubElement(ppr, q("tabs"))
    ET.SubElement(tabs, q("tab"), {q("val"): "right", q("leader"): "dot", q("pos"): "6840"})
    for child in list(paragraph):
        if child is not ppr:
            paragraph.remove(child)
    title_run = ET.SubElement(paragraph, q("r"))
    title = ET.SubElement(title_run, q("t"))
    title.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    title.text = label
    tab_run = ET.SubElement(paragraph, q("r"))
    ET.SubElement(tab_run, q("tab"))
    page_run = ET.SubElement(paragraph, q("r"))
    page_text = ET.SubElement(page_run, q("t"))
    page_text.text = str(page)


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("Usage: update_docx_contents.py MASTER.docx TOC_PAGE_MAP_PDF.json")
    docx_path, map_path = map(Path, sys.argv[1:])
    page_map = json.loads(map_path.read_text(encoding="utf-8"))["pages"]
    with zipfile.ZipFile(docx_path) as zin:
        files = {name: zin.read(name) for name in zin.namelist()}
    root = ET.fromstring(files["word/document.xml"])
    body = root.find(q("body"))
    active = False
    updates = 0
    for paragraph in body.findall(q("p")):
        label = text_of(paragraph)
        if label == "Contents":
            active = True
            continue
        if active and label == "Preface":
            break
        if not active:
            continue
        match = re.match(r"Chapter (\d+)\.", label)
        key = f"Chapter {match.group(1)}" if match else None
        appendix = re.match(r"Appendix ([A-D])\b", label)
        if appendix:
            key = "Appendix " + appendix.group(1)
        elif label == "References":
            key = "References"
        if key and key in page_map:
            set_text_with_page(paragraph, label, int(page_map[key]))
            updates += 1
    if updates != 23:
        raise SystemExit(f"Expected 23 contents entries with page locators; updated {updates}.")
    files["word/document.xml"] = preserve_ignorable_bindings(ET.tostring(root, encoding="utf-8", xml_declaration=True))
    temp = docx_path.with_name(docx_path.stem + "_contents.tmp")
    with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as zout:
        for name, data in files.items():
            zout.writestr(name, data)
    temp.replace(docx_path)
    print(f"Added checked print-page locators to {updates} editable contents entries.")


if __name__ == "__main__":
    main()
