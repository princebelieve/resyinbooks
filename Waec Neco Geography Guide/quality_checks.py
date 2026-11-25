"""Structural checks for the Geography handbook DOCX; standard-library only."""
from __future__ import annotations

import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PKGREL = "{http://schemas.openxmlformats.org/package/2006/relationships}"


def q(ns: str, local: str) -> str:
    return f"{ns}{local}"


def inspect_docx(path: Path) -> list[str]:
    report: list[str] = []
    with zipfile.ZipFile(path) as package:
        names = set(package.namelist())
        root = ET.fromstring(package.read("word/document.xml"))
        paragraphs = [
            "".join(node.text or "" for node in p.findall(".//" + W + "t")).strip()
            for p in root.findall(".//" + W + "p")
        ]
        paragraphs = [p for p in paragraphs if p]
        text = "\n".join(paragraphs)
        starts = [(i, int(m.group(1))) for i, p in enumerate(paragraphs)
                  if (m := re.match(r"^CHAPTER\s+(\d+)\s*$", p, re.I))]
        chapter_ids = [n for _, n in starts]
        report.append(f"Chapters found: {len(starts)} ({chapter_ids})")
        expected = list(range(1, 19))
        report.append(f"Chapter sequence: {'PASS' if chapter_ids == expected else 'FAIL'}")
        image_count = sum(name.startswith("word/media/") for name in names)
        drawing_count = len(root.findall(".//" + WP + "inline")) + len(root.findall(".//" + WP + "anchor"))
        report.append(f"Embedded media files: {image_count}; placed drawings: {drawing_count}")
        rel_path = "word/_rels/document.xml.rels"
        rel_root = ET.fromstring(package.read(rel_path)) if rel_path in names else ET.Element("Relationships")
        rel_targets = {rel.get("Id", ""): rel.get("Target", "") for rel in rel_root}
        referenced_rel_ids = {
            node.get(q(R, "embed"), "")
            for node in root.findall(".//" + A + "blip")
            if node.get(q(R, "embed"))
        }
        missing_targets = sorted(rid for rid in referenced_rel_ids if rid not in rel_targets)
        missing_media = sorted(
            target for rid, target in rel_targets.items()
            if rid in referenced_rel_ids and target.startswith("media/")
            and f"word/{target}" not in names
        )
        unused_image_rels = sorted(
            rid for rid, target in rel_targets.items()
            if target.startswith("media/") and rid not in referenced_rel_ids
        )
        report.append(
            f"Image relationships: {'PASS' if not missing_targets and not missing_media else 'FAIL'} "
            f"(unresolved IDs {missing_targets or 'none'}; missing files {missing_media or 'none'})"
        )
        report.append(f"Unreferenced image relationships: {unused_image_rels or 'none'}")
        no_alt = [
            node.get("id", "?") for node in root.findall(".//" + WP + "docPr")
            if not (node.get("descr") or "").strip()
        ]
        report.append(f"Illustration alt text: {'PASS' if not no_alt else 'FAIL'} (missing on {no_alt or 'none'})")
        report.append(f"Unresolved placeholder scan: {'FAIL' if re.search(r'\[(?:TODO|TBD|PLACEHOLDER|INSERT)|\bLorem ipsum\b', text, re.I) else 'PASS'}")
        hyperlinks = [rel.get("Target", "") for rel in rel_root if rel.get("TargetMode") == "External"]
        broken: list[str] = []
        for target in hyperlinks:
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            broken.append(target)
        report.append(f"External hyperlink targets: {len(hyperlinks)}; suspicious non-web targets: {broken or 'none'}")
        for pos, (start, chapter) in enumerate(starts):
            end = starts[pos + 1][0] if pos + 1 < len(starts) else len(paragraphs)
            part = paragraphs[start:end]
            paragraph_elements = root.findall(".//" + W + "p")
            drawing_paragraphs = 0
            figure_captions: list[str] = []
            capture = False
            for p in paragraph_elements:
                ptext = "".join(node.text or "" for node in p.findall(".//" + W + "t")).strip()
                chapter_match = re.fullmatch(r"CHAPTER\s+(\d+)", ptext, re.I)
                if chapter_match:
                    capture = int(chapter_match.group(1)) == chapter
                    continue
                if capture:
                    drawing_paragraphs += len(p.findall(".//" + WP + "inline"))
                    pstyle = p.find("./" + W + "pPr/" + W + "pStyle")
                    is_caption = pstyle is not None and pstyle.get(W + "val") == "Caption"
                    if is_caption and re.match(rf"Figure\s+{chapter}\.\d+", ptext):
                        figure_captions.append(ptext)
            caption_numbers = [
                int(m.group(1)) for caption in figure_captions
                if (m := re.match(rf"Figure\s+{chapter}\.(\d+)", caption))
            ]
            figure_pass = drawing_paragraphs > 0 and len(caption_numbers) == drawing_paragraphs and caption_numbers == list(range(1, len(caption_numbers) + 1))
            report.append(f"Chapter {chapter:02}: {'PASS' if figure_pass else 'FAIL'} illustration/caption check (drawings {drawing_paragraphs}; captions {caption_numbers})")
            # Conservative count of numbered question paragraphs within each labeled section.
            objective_at = next((i for i, p in enumerate(part)
                                 if re.search(r"\b(objective mini-test|objective practice|multiple-choice practice)\b", p, re.I)), None)
            theory_at = next((i for i, p in enumerate(part)
                              if re.search(r"\b(theory practice|theory and model|structured theory|theory questions)\b", p, re.I)), None)
            objective_count = 0
            theory_count = 0
            if objective_at is not None:
                stop = theory_at if theory_at is not None else len(part)
                objective_count = sum(bool(re.match(r"^(?:\d+[.)]|\d+\.\d+)\s+", p)) for p in part[objective_at + 1:stop])
            if theory_at is not None:
                answers_at = next((i for i, p in enumerate(part[theory_at + 1:], theory_at + 1)
                                   if re.search(r"^Answers?(?: and explanations)?$|^Multiple-choice key$", p, re.I)), len(part))
                theory_count = sum(bool(re.match(r"^(?:\d+[.)]|Question\s+[A-Z]:)\s*", p, re.I)) for p in part[theory_at + 1:answers_at])
            if objective_count < 15 or theory_count < 5:
                report.append(f"Chapter {chapter:02}: FAIL minimum question count (MCQ {objective_count}/15; theory {theory_count}/5)")
            else:
                report.append(f"Chapter {chapter:02}: PASS question count (MCQ {objective_count}; theory {theory_count})")
        report.append(f"Tracked edits/comments: {len(root.findall('.//' + W + 'ins')) + len(root.findall('.//' + W + 'del')) + len(root.findall('.//' + W + 'commentRangeStart'))}")
    return report


if __name__ == "__main__":
    # Default to the current production master. The earlier expanded manuscript
    # is retained as an input artifact and is not the final edited book.
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("Revision_Handbook_6x9_Master.docx")
    results = inspect_docx(target)
    print("\n".join(results))
    failed = any("FAIL" in line for line in results)
    print(f"\nOverall: {'FAIL' if failed else 'PASS'}")
    sys.exit(1 if failed else 0)
