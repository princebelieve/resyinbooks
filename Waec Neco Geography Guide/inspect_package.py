"""Validate ZIP integrity and XML parts for the production DOCX/EPUB."""
from __future__ import annotations
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

targets = [Path(arg) for arg in sys.argv[1:]] or [
    Path("Revision_Handbook_6x9_Master.docx"), Path("Revision_Handbook.epub")
]
failed = False
for path in targets:
    if not path.is_file():
        print(f"FAIL {path}: file not found")
        failed = True
        continue
    with zipfile.ZipFile(path) as package:
        corrupt = package.testzip()
        xml_errors = []
        for name in package.namelist():
            if name.endswith((".xml", ".rels", ".opf", ".xhtml", ".ncx")):
                try:
                    ET.fromstring(package.read(name))
                except Exception as exc:
                    xml_errors.append((name, str(exc)))
    ok = corrupt is None and not xml_errors
    failed |= not ok
    print(f"{'PASS' if ok else 'FAIL'} {path}: ZIP={'valid' if corrupt is None else corrupt}; "
          f"entries={len(package.namelist())}; XML errors={xml_errors or 'none'}")
sys.exit(1 if failed else 0)
