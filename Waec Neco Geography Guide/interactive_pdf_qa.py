"""Check linked contents, navigation outlines, online cover crop and PDF order."""
from __future__ import annotations
import json, re, struct, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
import pymupdf

failures = 0
def check(label: str, passed: bool, detail: str = "") -> None:
    global failures
    failures += not passed
    print(f"{'PASS' if passed else 'FAIL'}  {label}" + (f" — {detail}" if detail else ""))

pages = json.loads(Path("TOC_PAGE_MAP_PDF.json").read_text(encoding="utf-8"))["pages"]
interior = pymupdf.open("Revision_Handbook_6x9_Print_Interior.pdf")
store = pymupdf.open("Revision_Handbook_Online_Store_Front_Cover_First.pdf")
expected = [pages[f"Chapter {n}"] - 1 for n in range(1, 19)] + [
    pages[f"Appendix {letter}"] - 1 for letter in "ABCD"
] + [pages["References"] - 1]
base_links = interior[1].get_links()
store_links = store[2].get_links()
check("Print contents page has 23 internal links",len(base_links)==23,str(len(base_links)))
check("Store contents page has 23 internal links",len(store_links)==23,str(len(store_links)))
check("Print contents links target each chapter and back-matter entry",
      [x.get("page") for x in base_links]==expected,str([x.get("page") for x in base_links]))
check("Store contents links target each chapter and back-matter entry after cover insertion",
      [x.get("page") for x in store_links]==[x+1 for x in expected],str([x.get("page") for x in store_links]))
check("Print PDF has 23 navigation bookmarks",len(interior.get_toc())==23,str(len(interior.get_toc())))
check("Store PDF has 23 navigation bookmarks",len(store.get_toc())==23,str(len(store.get_toc())))
check("Store PDF starts with a single 6 x 9 cover page",
      len(store)==len(interior)+1 and tuple(store[0].rect)==(0.0,0.0,432.0,648.0),
      f"store={len(store)} pages; interior={len(interior)} pages; cover={store[0].rect}")
check("Store PDF cover page is image-only",len(store[0].get_images())==1 and not store[0].get_text().strip(),
      f"images={len(store[0].get_images())}; text={bool(store[0].get_text().strip())}")
check("Store PDF interior starts immediately after cover",
      store[1].get_text()==interior[0].get_text(),"page 2 text matches print interior page 1")
# Confirm every bibliography URL has a complete clickable destination in both PDFs.
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
with zipfile.ZipFile("Revision_Handbook_6x9_Master.docx") as package:
    root = ET.fromstring(package.read("word/document.xml"))
paragraphs = ["".join(t.text or "" for t in p.findall(".//" + W + "t")).strip()
              for p in root.findall(".//" + W + "body/" + W + "p")]
reference_start = max(i for i, value in enumerate(paragraphs) if value == "References")
source_urls = {url.rstrip(".,;") for value in paragraphs[reference_start + 1:]
               for url in re.findall(r"https?://\S+", value)}
print_urls = {link["uri"] for page in interior for link in page.get_links() if link.get("uri")}
store_urls = {link["uri"] for page in store for link in page.get_links() if link.get("uri")}
check("Print PDF bibliography links retain all complete source URLs",
      source_urls <= print_urls,
      f"{len(source_urls & print_urls)}/{len(source_urls)} source URLs linked")
check("Store PDF bibliography links retain all complete source URLs",
      source_urls <= store_urls,
      f"{len(source_urls & store_urls)}/{len(source_urls)} source URLs linked")
with zipfile.ZipFile("Revision_Handbook.epub") as package:
    epub_hrefs = set()
    for name in package.namelist():
        if name.startswith("OEBPS/") and name.endswith((".xhtml", ".html")):
            page_root = ET.fromstring(package.read(name))
            epub_hrefs.update(element.get("href") for element in page_root.iter()
                              if element.get("href", "").startswith("http"))
check("EPUB bibliography links retain all complete source URLs",
      source_urls <= epub_hrefs,
      f"{len(source_urls & epub_hrefs)}/{len(source_urls)} source URLs linked")
png=Path("Revision_Handbook_Online_Store_Front_Cover.png").read_bytes()
valid_png=png[:8]==b"\x89PNG\r\n\x1a\n"
width,height=struct.unpack(">II",png[16:24]) if valid_png else (0,0)
check("Online-store front-cover PNG is a high-resolution portrait image",
      valid_png and width>=1700 and height>=2600 and 1.48<height/width<1.52,
      f"{width} x {height} px")
print(f"\nOVERALL: {'PASS' if failures==0 else 'FAIL'}")
raise SystemExit(1 if failures else 0)
