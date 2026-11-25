"""Build an in-progress editable DOCX from the source plus revised chapter Markdown.

Uses only Python's standard library so the project remains reproducible without
adding external build dependencies. This initial builder supports inline SVG.
"""
from __future__ import annotations

import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"
ASVG = "http://schemas.microsoft.com/office/drawing/2016/SVG/main"
PKGREL = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"

for prefix, uri in {
    "w": W, "r": R, "wp": WP, "a": A, "pic": PIC, "asvg": ASVG,
    "rel": PKGREL, "ct": CT,
}.items():
    ET.register_namespace(prefix, uri)


def q(ns: str, local: str) -> str:
    return f"{{{ns}}}{local}"


def preserve_ignorable_bindings(data: bytes) -> bytes:
    """ElementTree drops namespace declarations used only inside mc:Ignorable values."""
    xml = data.decode("utf-8")
    required = {
        "w14": "http://schemas.microsoft.com/office/word/2010/wordml",
        "wp14": "http://schemas.microsoft.com/office/word/2010/wordprocessingDrawing",
    }
    match = re.search(r"(?:Ignorable=|:Ignorable=)\"([^\"]*)\"", xml)
    if match:
        tokens = match.group(1).split()
        missing = [(prefix, uri) for prefix, uri in required.items() if prefix in tokens and f"xmlns:{prefix}=\"" not in xml]
        if missing:
            root = re.search(r"<[^!?][^>]*>", xml)
            if root:
                decl = "".join(f' xmlns:{p}=\"{u}\"' for p,u in missing)
                xml = xml[:root.end()-1] + decl + xml[root.end()-1:]
    return xml.encode("utf-8")


def paragraph(text: str, style: str = "Normal") -> ET.Element:
    p = ET.Element(q(W, "p"))
    ppr = ET.SubElement(p, q(W, "pPr"))
    ET.SubElement(ppr, q(W, "pStyle"), {q(W, "val"): style})
    run = ET.SubElement(p, q(W, "r"))
    t = ET.SubElement(run, q(W, "t"))
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    t.text = text
    return p


def image_paragraph(rel_id: str, ordinal: int, description: str, aspect: float = 1100 / 720, width_in: float = 4.2) -> ET.Element:
    emu = 914400
    height_in = width_in / aspect
    height_in = min(height_in, 5.3)
    width_in = min(width_in, height_in * aspect)
    cx, cy = int(width_in * emu), int(height_in * emu)
    p = ET.Element(q(W, "p"))
    ppr = ET.SubElement(p, q(W, "pPr"))
    ET.SubElement(ppr, q(W, "jc"), {q(W, "val"): "center"})
    run = ET.SubElement(p, q(W, "r"))
    drawing = ET.SubElement(run, q(W, "drawing"))
    inline = ET.SubElement(drawing, q(WP, "inline"), {"distT": "0", "distB": "0", "distL": "0", "distR": "0"})
    ET.SubElement(inline, q(WP, "extent"), {"cx": str(cx), "cy": str(cy)})
    ET.SubElement(inline, q(WP, "effectExtent"), {"l": "0", "t": "0", "r": "0", "b": "0"})
    docpr = ET.SubElement(inline, q(WP, "docPr"), {"id": str(ordinal), "name": f"Figure {ordinal}"})
    docpr.set("descr", description)
    ET.SubElement(inline, q(WP, "cNvGraphicFramePr"))
    graphic = ET.SubElement(inline, q(A, "graphic"))
    data = ET.SubElement(graphic, q(A, "graphicData"), {"uri": "http://schemas.openxmlformats.org/drawingml/2006/picture"})
    pic = ET.SubElement(data, q(PIC, "pic"))
    nv = ET.SubElement(pic, q(PIC, "nvPicPr"))
    ET.SubElement(nv, q(PIC, "cNvPr"), {"id": str(ordinal), "name": f"Figure_{ordinal}", "descr": description})
    ET.SubElement(nv, q(PIC, "cNvPicPr"))
    fill = ET.SubElement(pic, q(PIC, "blipFill"))
    blip = ET.SubElement(fill, q(A, "blip"), {q(R, "embed"): rel_id})
    ext_list = ET.SubElement(blip, q(A, "extLst"))
    ext = ET.SubElement(ext_list, q(A, "ext"), {"uri": "{96DAC541-7B7A-43D3-8B79-37D633B846F1}"})
    ET.SubElement(ext, q(ASVG, "svgBlip"), {q(R, "embed"): rel_id})
    stretch = ET.SubElement(fill, q(A, "stretch"))
    ET.SubElement(stretch, q(A, "fillRect"))
    sp = ET.SubElement(pic, q(PIC, "spPr"))
    xfrm = ET.SubElement(sp, q(A, "xfrm"))
    ET.SubElement(xfrm, q(A, "off"), {"x": "0", "y": "0"})
    ET.SubElement(xfrm, q(A, "ext"), {"cx": str(cx), "cy": str(cy)})
    geom = ET.SubElement(sp, q(A, "prstGeom"), {"prst": "rect"})
    ET.SubElement(geom, q(A, "avLst"))
    return p


def parse_markdown(path: Path, image_rels: dict[str, tuple[str, float]], docpr_start: int) -> list[ET.Element]:
    lines = path.read_text(encoding="utf-8").splitlines()
    out: list[ET.Element] = []
    saw_chapter_title = False
    next_figure_id = docpr_start
    skip_status = False
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line == "## Editorial status":
            skip_status = True
            continue
        if skip_status:
            continue
        image_match = re.match(r"!\[[^\]]*\]\(([^)]+)\)", line)
        if image_match:
            image_name = Path(image_match.group(1).strip()).name
            if image_name not in image_rels:
                raise ValueError(f"Image {image_name} referenced in {path} has no relationship")
            rel_id, aspect = image_rels[image_name]
            description = image_match.group(0).split("](", 1)[0][2:]
            out.append(image_paragraph(rel_id, next_figure_id, description, aspect))
            next_figure_id += 1
            continue
        if line.startswith("# "):
            title = line[2:].strip()
            m = re.match(r"Chapter\s+(\d+)\s+[—-]\s*(.+)", title, re.I)
            if m:
                n, name = m.groups()
                chapter_heading = paragraph(f"CHAPTER {n}", "Heading1")
                ET.SubElement(chapter_heading.find(q(W, "pPr")), q(W, "pageBreakBefore"))
                out.append(chapter_heading)
                out.append(paragraph(name, "Heading2"))
                saw_chapter_title = True
            else:
                out.append(paragraph(title, "Heading1"))
            continue
        if line.startswith("## "):
            out.append(paragraph(line[3:].strip(), "Heading2"))
            continue
        if line.startswith("### "):
            out.append(paragraph(line[4:].strip(), "Heading3"))
            continue
        if line.startswith("#### "):
            out.append(paragraph(line[5:].strip(), "Heading4"))
            continue
        if line.startswith("|") and line.endswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if all(re.fullmatch(r"[-: ]+", c or " ") for c in cells):
                continue
            if cells and cells[0] in {"No.", "---"}:
                continue
            # Render answer-key table rows as readable paragraphs without relying on fixed-width layout.
            if len(cells) >= 3 and cells[0].isdigit():
                out.append(paragraph(f"{cells[0]}. Answer {cells[1]}. {cells[2]}"))
            else:
                out.append(paragraph(" | ".join(cells)))
            continue
        if line.startswith("*Figure ") and line.endswith("*"):
            out.append(paragraph(line.strip("*"), "Caption"))
            continue
        clean = re.sub(r"\*\*(.*?)\*\*", r"\1", line)
        clean = re.sub(r"\*(.*?)\*", r"\1", clean)
        out.append(paragraph(clean))
    if not saw_chapter_title:
        raise ValueError(f"No Chapter title detected in {path}")
    return out


def main() -> None:
    if len(sys.argv) < 4:
        raise SystemExit("Usage: python build_master.py SOURCE.docx OUTPUT.docx CHAPTER.md [CHAPTER.md ...]")
    src, dest = Path(sys.argv[1]), Path(sys.argv[2])
    revised_files = [Path(value) for value in sys.argv[3:]]
    if not src.is_file() or any(not path.is_file() for path in revised_files):
        raise SystemExit("Source DOCX and all revised Markdown chapters must exist.")
    with zipfile.ZipFile(src) as zin:
        files = {name: zin.read(name) for name in zin.namelist()}
    doc = ET.fromstring(files["word/document.xml"])
    body = doc.find(q(W, "body"))
    children = list(body)
    chapter_indexes: dict[int, int] = {}
    for index, element in enumerate(children):
        if element.tag == q(W, "p"):
            text = "".join((t.text or "") for t in element.findall(".//" + q(W, "t"))).strip()
            m = re.fullmatch(r"CHAPTER\s+(\d+)", text, re.I)
            if m:
                chapter_indexes[int(m.group(1))] = index
    rels = ET.fromstring(files["word/_rels/document.xml.rels"])
    used = {int(m.group(1)) for rel in rels for m in [re.fullmatch(r"rId(\d+)", rel.get("Id", ""))] if m}
    rel_num = max(used, default=0) + 1
    image_rels: dict[str, tuple[str, float]] = {}
    for revised in revised_files:
        for image_path in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", revised.read_text(encoding="utf-8")):
            asset = (revised.parent / image_path.strip()).resolve()
            if not asset.is_file():
                raise SystemExit(f"Missing image asset: {asset}")
            name = asset.name
            if name not in image_rels:
                relation_id = f"rId{rel_num}"
                rel_num += 1
                ET.SubElement(rels, q(PKGREL, "Relationship"), {
                    "Id": relation_id,
                    "Type": "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image",
                    "Target": f"media/{name}",
                })
                try:
                    svg_root = ET.parse(asset).getroot()
                    view_box = [float(v) for v in svg_root.attrib.get("viewBox", "0 0 1100 720").split()]
                    aspect = view_box[2] / view_box[3]
                except Exception:
                    aspect = 1100 / 720
                image_rels[name] = (relation_id, aspect)
                files[f"word/media/{name}"] = asset.read_bytes()
    if not image_rels:
        raise SystemExit("Revised Markdown chapters must reference at least one SVG image.")
    docpr_max = max((int(node.get("id", "0")) for node in doc.findall(".//" + q(WP, "docPr"))), default=0)
    chapter_updates: dict[int, tuple[Path, list[ET.Element]]] = {}
    for revised in revised_files:
        m = re.match(r"CHAPTER_(\d+)_", revised.name, re.I)
        if not m:
            raise SystemExit(f"Revised chapter filename must begin CHAPTER_NN_: {revised.name}")
        chapter_no = int(m.group(1))
        chapter_updates[chapter_no] = (revised, parse_markdown(revised, image_rels, docpr_max + 1))
        docpr_max += len(re.findall(r"!\[[^\]]*\]\([^)]+\)", revised.read_text(encoding="utf-8")))
    for chapter_no in sorted(chapter_updates, reverse=True):
        all_children = list(body)
        starts: dict[int, int] = {}
        for index, element in enumerate(all_children):
            if element.tag == q(W, "p"):
                text = "".join((t.text or "") for t in element.findall(".//" + q(W, "t"))).strip()
                m = re.fullmatch(r"CHAPTER\s+(\d+)", text, re.I)
                if m:
                    starts[int(m.group(1))] = index
        if chapter_no not in starts:
            raise SystemExit(f"Could not find Chapter {chapter_no} in source DOCX.")
        start = starts[chapter_no]
        if chapter_no + 1 in starts:
            end = starts[chapter_no + 1]
        elif chapter_no == max(starts):
            end = len(all_children) - (1 if all_children and all_children[-1].tag == q(W, "sectPr") else 0)
        else:
            raise SystemExit(f"Could not find Chapter {chapter_no} and its following boundary in source DOCX.")
        for old in all_children[start:end]:
            body.remove(old)
        offset = list(body).index(list(body)[start])
        nodes = chapter_updates[chapter_no][1]
        for index, node in enumerate(nodes):
            body.insert(offset + index, node)

    # Drop stale image links/media left behind when original chapter figures are replaced.
    used_image_ids = {
        node.get(q(R, "embed"), "")
        for node in doc.findall(".//" + q(A, "blip"))
        if node.get(q(R, "embed"))
    }
    removed_targets: set[str] = set()
    for rel in list(rels):
        if rel.get("Type", "").endswith("/image") and rel.get("Id") not in used_image_ids:
            removed_targets.add(rel.get("Target", ""))
            rels.remove(rel)
    other_media_names: set[str] = set()
    other_media_names.update(
        Path(rel.get("Target", "")).name for rel in rels
        if rel.get("Target", "").replace("\\", "/").startswith("media/")
        or "/media/" in rel.get("Target", "").replace("\\", "/")
    )
    for rel_file, data in files.items():
        if not rel_file.endswith(".rels") or rel_file == "word/_rels/document.xml.rels":
            continue
        try:
            other_root = ET.fromstring(data)
        except ET.ParseError:
            continue
        other_media_names.update(
            Path(rel.get("Target", "")).name for rel in other_root
            if rel.get("Target", "").replace("\\", "/").startswith("media/")
            or "/media/" in rel.get("Target", "").replace("\\", "/")
        )
    for target in removed_targets:
        media_name = Path(target).name
        media_path = f"word/media/{media_name}"
        if media_name and media_name not in other_media_names:
            files.pop(media_path, None)

    types = ET.fromstring(files["[Content_Types].xml"])
    if not any(el.get("Extension") == "svg" for el in types.findall(q(CT, "Default"))):
        ET.SubElement(types, q(CT, "Default"), {"Extension": "svg", "ContentType": "image/svg+xml"})
    files["word/document.xml"] = preserve_ignorable_bindings(ET.tostring(doc, encoding="utf-8", xml_declaration=True))
    files["word/_rels/document.xml.rels"] = ET.tostring(rels, encoding="utf-8", xml_declaration=True)
    files["[Content_Types].xml"] = ET.tostring(types, encoding="utf-8", xml_declaration=True)
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zout:
        for name, data in files.items():
            zout.writestr(name, data)
    print(f"Built {dest} with {len(chapter_updates)} revised chapter(s) and embedded SVG artwork.")


if __name__ == "__main__":
    main()
