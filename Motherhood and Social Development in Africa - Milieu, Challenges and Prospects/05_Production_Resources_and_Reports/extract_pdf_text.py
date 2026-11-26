"""Extract text from the supplied ReportLab PDF using Python's standard library."""
from __future__ import annotations

import base64
import re
import zlib
from pathlib import Path


def objects(pdf: bytes) -> dict[int, bytes]:
    return {int(m.group(1)): m.group(2) for m in re.finditer(rb"(\d+)\s+\d+\s+obj\b(.*?)endobj", pdf, re.S)}


def stream(obj: bytes) -> bytes:
    data = obj.split(b"stream", 1)[1].split(b"endstream", 1)[0].lstrip(b"\r\n").rstrip(b"\r\n")
    if b"/ASCII85Decode" in obj:
        data = base64.a85decode(data[:-2] if data.endswith(b"~>") else data)
    if b"/FlateDecode" in obj:
        data = zlib.decompress(data)
    return data


def literal(raw: bytes) -> bytes:
    out = bytearray()
    i = 0
    esc = {ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("b"): 8, ord("f"): 12}
    while i < len(raw):
        c = raw[i]
        if c == 92 and i + 1 < len(raw):
            i += 1
            c = raw[i]
            if c in esc:
                out.append(esc[c])
            elif c in b"()\\":
                out.append(c)
            elif 48 <= c <= 55:
                digits = bytes([c])
                for _ in range(2):
                    if i + 1 < len(raw) and 48 <= raw[i + 1] <= 55:
                        i += 1
                        digits += bytes([raw[i]])
                    else:
                        break
                out.append(int(digits, 8) & 255)
            elif c not in (10, 13):
                out.append(c)
        else:
            out.append(c)
        i += 1
    return bytes(out)


def cmap_for(data: bytes) -> dict[int, str]:
    result: dict[int, str] = {}
    for block in re.findall(rb"beginbfchar(.*?)endbfchar", data, re.S):
        for src, dst in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
            result[int(src, 16)] = bytes.fromhex(dst.decode()).decode("utf-16-be", "replace")
    for block in re.findall(rb"beginbfrange(.*?)endbfrange", data, re.S):
        for a, b, c in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(?:<([0-9A-Fa-f]+)>|\[([^]]+)\])", block):
            start, stop = int(a, 16), int(b, 16)
            if c:
                base = int(c, 16)
                width = len(c) // 2
                for off, code in enumerate(range(start, min(stop, start + 4095) + 1)):
                    result[code] = (base + off).to_bytes(width, "big").decode("utf-16-be", "replace")
    return result


def decode_text(raw: bytes, cmap: dict[int, str]) -> str:
    if not cmap:
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return raw.decode("cp1252", "replace")
    width = max(1, max(cmap).bit_length() + 7 >> 3)
    if width > 4 or len(raw) % width:
        return raw.decode("cp1252", "replace")
    return "".join(cmap.get(int.from_bytes(raw[i:i + width], "big"), "�") for i in range(0, len(raw), width))


def repair_mojibake(text: str) -> str:
    """Undo UTF-8 bytes that were mistakenly interpreted as Windows-1252."""
    replacements = {
        "Â©": "©", "â€”": "—", "â€“": "–", "â€™": "’", "â€˜": "‘",
        "â€œ": "“", "â€\x9d": "”", "â€¢": "•", "Ã©": "é", "Ã¨": "è",
        "Ã¡": "á", "Ã³": "ó", "Ã¼": "ü", "Ã±": "ñ",
    }
    for source, target in replacements.items():
        text = text.replace(source, target)
    return text


def shown_strings(data: bytes):
    token = re.compile(rb"\((?:\\.|[^\\)])*\)\s*Tj|\[(.*?)\]\s*TJ", re.S)
    for m in token.finditer(data):
        item = m.group(0)
        if item.startswith(b"("):
            body = item[1:item.rfind(b")")]
            yield literal(body)
        else:
            for s in re.findall(rb"\(((?:\\.|[^\\)])*)\)", m.group(1), re.S):
                yield literal(s)


def main() -> None:
    base = Path(__file__).resolve().parents[1]
    source = base / "01_Original_Manuscript" / "Motherhood_and_Social_Development_in_Africa.pdf"
    pdf = source.read_bytes()
    objs = objects(pdf)
    maps: dict[str, dict[int, str]] = {}
    font_refs = re.findall(rb"/(F[0-9]+\+?\d*)\s+(\d+)\s+0\s+R", objs[1])
    for font, font_id in font_refs:
        obj = objs[int(font_id)]
        ref = re.search(rb"/ToUnicode\s+(\d+)\s+0\s+R", obj)
        if font and ref:
            maps[font.decode()] = cmap_for(stream(objs[int(ref.group(1))]))
    pages = sorted((oid, obj) for oid, obj in objs.items() if re.search(rb"/Type\s*/Page\b", obj))
    out: list[str] = []
    for page_no, (oid, obj) in enumerate(pages, 1):
        refs = re.findall(rb"/Contents\s+(\d+)\s+0\s+R", obj)
        out.append(f"\n\n===== PAGE {page_no} =====\n")
        if not refs:
            continue
        content = stream(objs[int(refs[0])])
        for block in re.findall(rb"BT(.*?)ET", content, re.S):
            font_match = re.search(rb"/(F[\w+]+)\s+[\d.]+\s+Tf", block)
            font = font_match.group(1).decode() if font_match else "F1"
            cmap = maps.get(font, {})
            text_runs: list[str] = []
            for match in re.finditer(rb"\((?:\\.|[^\\)])*\)\s*Tj|\[(.*?)\]\s*TJ", block, re.S):
                item = match.group(0)
                if item.startswith(b"("):
                    raw = literal(item[1:item.rfind(b")")])
                    text_runs.append(decode_text(raw, cmap))
                else:
                    strings = re.findall(rb"\(((?:\\.|[^\\)])*)\)", match.group(1), re.S)
                    text_runs.append("".join(decode_text(literal(s), cmap) for s in strings))
            text = " ".join(s for s in text_runs if s).strip()
            if text:
                out.append(text + "\n")
    dest = base / "02_Editorial_and_Editable_DOCX" / "Source_Extracted_Page_By_Page.txt"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(repair_mojibake("".join(out)), encoding="utf-8")
    print(f"Extracted {len(pages)} pages to {dest}")


if __name__ == "__main__":
    main()
