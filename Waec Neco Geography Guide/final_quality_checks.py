"""End-to-end structural and delivery checks for the Geography textbook package."""
from __future__ import annotations
import collections,re,sys,zipfile,xml.etree.ElementTree as ET
from pathlib import Path

W="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
WP="{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
R="{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PKG="{http://www.idpf.org/2007/opf}"
CNTR="{urn:oasis:names:tc:opendocument:xmlns:container}"
results=[]
def check(name,ok,detail=""):
    results.append((name,bool(ok),detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}"+(f" — {detail}" if detail else ""))

master=Path("Revision_Handbook_6x9_Master.docx")
epub=Path("Revision_Handbook.epub")
pdf=Path("Revision_Handbook_6x9_Print_Interior.pdf")
cover=Path("Revision_Handbook_Full_Wrap_Cover.pdf")
svg_cover=Path("Revision_Handbook_Full_Wrap_Cover.svg")
store_pdf=Path("Revision_Handbook_Online_Store_Front_Cover_First.pdf")
store_cover=Path("Revision_Handbook_Online_Store_Front_Cover.png")
required=[master,epub,pdf,cover,svg_cover,store_pdf,store_cover]
check("All requested editable/print/ebook/wrap-cover files exist",all(p.is_file() for p in required),", ".join(str(p) for p in required))

chapters=sorted(Path.cwd().glob("CHAPTER_[0-9][0-9]_COMPLETE.md"))
check("18 source chapters exist",len(chapters)==18,str(len(chapters)))
expected=[f"CHAPTER_{n:02}_COMPLETE.md" for n in range(1,19)]
check("Chapter source names/order are complete",[p.name for p in chapters]==expected)
all_figures=set()
for chapter in chapters:
    text=chapter.read_text(encoding="utf-8")
    images=re.findall(r"!\[[^\]]*\]\(([^)]+\.svg)\)",text)
    captions=re.findall(r"(?m)^\*Figure\s+(\d+)\.(\d+)\.",text)
    figure_nums=[int(n) for c,n in captions if int(c)==int(chapter.name[8:10])]
    check(f"{chapter.stem}: figure/caption order",len(images)>0 and len(images)==len(figure_nums) and figure_nums==list(range(1,len(images)+1)))
    for image in images:
        name=Path(image).name; all_figures.add(name)
        try: ET.parse(Path(image))
        except Exception: check(f"SVG parses: {name}",False); continue
        check(f"SVG exists and parses: {name}",Path(image).is_file())
    # Count original objective prompts before structured theory.
    lines=text.splitlines(); oi=next((i for i,l in enumerate(lines) if re.search(r"^## .*?(multiple-choice practice|mixed objective practice|objective mini-test)",l,re.I)),None)
    ti=next((i for i,l in enumerate(lines) if i>(oi or 0) and re.search(r"^## .*?(structured theory|theory practice|theory questions)",l,re.I)),None)
    mcqs=sum(bool(re.match(r"^\d+\.\s+.+\?*\s+A\.",l)) for l in lines[(oi or 0)+1:(ti or len(lines))]) if oi is not None else 0
    check(f"{chapter.stem}: at least 15 original MCQs",mcqs>=15,str(mcqs))
    table_keys=re.findall(r"(?m)^\|\s*(\d+)\s*\|\s*([A-D])\s*\|",text)
    bold_keys=re.findall(r"\*\*\s*(\d+)\s+[^\w\s]\s+([A-D])\.",text)
    if table_keys:
        mcq_keys=table_keys
    elif bold_keys:
        mcq_keys=bold_keys
    else:
        ks=text.find("### Multiple-choice key")
        ke=text.find("## Theory practice",ks)
        keysec=text[ks:ke if ke>=0 else len(text)] if ks>=0 else ""
        mcq_keys=re.findall(r"(?m)^(\d+)\.\s*([A-D])\s+[^\w\s]",keysec)
    key_numbers=[int(n) for n,_ in mcq_keys]
    key_counts=collections.Counter(letter for _,letter in mcq_keys)
    balanced=(len(mcq_keys)==mcqs and key_numbers==list(range(1,mcqs+1)) and
              all(key_counts[x]>=3 for x in "ABCD") and max(key_counts.values(),default=0)<=5)
    check(f"{chapter.stem}: answer positions are balanced",balanced,str(dict(key_counts)))
    end=next((i for i,l in enumerate(lines[(ti or 0)+1:],(ti or 0)+1) if re.match(r"^##+ Answers(?: and explanations)?$",l,re.I)),len(lines)) if ti is not None else 0
    structured=sum(bool(re.match(r"^(?:\d+\.\s+|###\s+\d+\.|Question\s+[A-Z]:)",l)) for l in lines[(ti or 0)+1:end]) if ti is not None else 0
    check(f"{chapter.stem}: at least five structured questions",structured>=5,str(structured))
    check(f"{chapter.stem}: answer section present",bool(re.search(r"^#{2,3} Answers(?: and explanations)?$",text,re.M)))
figure_assets={x.name for x in Path.cwd().glob("Figure_*.svg")}
check("Every source illustration is referenced once and all figures are placed",figure_assets==all_figures and len(all_figures)>0,f"referenced={len(all_figures)}; source assets={len(figure_assets)}; unreferenced={sorted(figure_assets-all_figures)}")

if master.exists():
    with zipfile.ZipFile(master) as z:
        badxml=[]
        for name in z.namelist():
            if name.endswith((".xml",".rels")):
                try:ET.fromstring(z.read(name))
                except Exception as exc:badxml.append(f"{name}: {exc}")
        doc=ET.fromstring(z.read("word/document.xml")); body=doc.find(W+"body")
        ps=body.findall(W+"p")
        pt=["".join(t.text or "" for t in p.findall(".//"+W+"t")).strip() for p in ps]
        reader_text="\n".join(pt).casefold()
        production_disclaimers=("provisional author attribution","publication authorisation pending","verification record",
                                "exact coverage of every current examination-board requirement","references and syllabus notes")
        check("DOCX omits production-status disclaimers",not any(x in reader_text for x in production_disclaimers))
        ch=[int(m.group(1)) for s in pt if (m:=re.fullmatch(r"CHAPTER\s+(\d+)",s))]
        check("DOCX XML and relationships parse",not badxml,"; ".join(badxml[:3]))
        check("DOCX has all 18 chapters in order",ch==list(range(1,19)),str(ch))
        pagesz=body.find(W+"sectPr/"+W+"pgSz")
        check("DOCX trim set to 6 x 9 inches",pagesz is not None and pagesz.get(W+"w")=="8640" and pagesz.get(W+"h")=="12960")
        drawings=len(doc.findall(".//"+WP+"inline"))+len(doc.findall(".//"+WP+"anchor"))
        check("DOCX drawings embedded and placed",drawings==len(all_figures),str(drawings))
        noalt=[x.get("id") for x in doc.findall(".//"+WP+"docPr") if not x.get("descr")]
        check("DOCX illustration alt descriptions",not noalt,str(noalt))
        rel=ET.fromstring(z.read("word/_rels/document.xml.rels")); ids={x.get("Id") for x in rel}
        unresolved=[x.get(R+"embed") for x in doc.findall(".//{http://schemas.openxmlformats.org/drawingml/2006/main}blip") if x.get(R+"embed") not in ids]
        check("DOCX image relationship IDs resolve",not unresolved,str(unresolved))
        chapter_entries=sum(s.startswith("Chapter ") and ". " in s for s in pt)
        toc_back=all(any(s.startswith(x) for s in pt) for x in ("Appendix A.","Appendix B.","Appendix C.","Appendix D.","References"))
        check("DOCX full contents and appendices are listed",chapter_entries>=18 and toc_back,f"chapter entries={chapter_entries}; back matter listed={toc_back}")
        check("DOCX formula sheet, glossary, answer guide, bibliography present",all(any(s.startswith(x) for s in pt) for x in ("Appendix A.","Appendix B.","Appendix D.","References")))
        glossary=[s for s in pt if re.match(r"^[A-Za-z][A-Za-z /–-]+: .+",s)]
        ref_start=max((i for i,s in enumerate(pt) if s=="References"),default=None)
        refs=[s for s in (pt[ref_start+2:] if ref_start is not None else []) if re.match(r"^\d+\. ",s)]
        check("DOCX contains 42-term glossary",sum(s.startswith(tuple(["Abrasion:","Afforestation:","Aquaculture:","Aquifer:","Bearing:","Biosphere:","CBD:","Climate:","Contour:","Crust:","Current:","Demography:","Drainage basin:","Erosion:","Estuary:","Fault:","GIS:","Gradient:","Hydrosphere:","Intervisibility:","Isopleth:","Karst:","Latitude:","Longitude:","Mass movement:","Migration:","Natural increase:","Ocean current:","Population density:","Raster:","Remote sensing:","Relief:","Representative fraction:","Salinity:","Settlement:","Soil profile:","Tectonics:","Tide:","Urbanisation:","Vector:","Weather:","Weathering:"])) for s in pt)>=42)
        check("DOCX has source references",len(refs)>=52,str(len(refs)))
        check("DOCX has no unresolved placeholders",not re.search(r"\[(?:TODO|TBD|PLACEHOLDER|INSERT)|\bLorem ipsum\b", "\n".join(pt),re.I))
        check("DOCX has no tracked insertions/deletions/comments",not any(doc.findall(".//"+W+x) for x in ("ins","del","commentRangeStart")))

if epub.exists():
    with zipfile.ZipFile(epub) as z:
        names=z.namelist(); check("EPUB mimetype first and uncompressed",names[0]=="mimetype" and z.getinfo("mimetype").compress_type==zipfile.ZIP_STORED and z.read("mimetype")==b"application/epub+zip")
        container=ET.fromstring(z.read("META-INF/container.xml")); opf_path=container.find(".//"+CNTR+"rootfile").get("full-path"); opf=ET.fromstring(z.read(opf_path))
        manifest=opf.find(PKG+"manifest"); hrefs={x.get("href") for x in manifest}; missing=[h for h in hrefs if f"OEBPS/{h}" not in names]
        check("EPUB manifest links resolve",not missing,str(missing[:5]))
        xhtml=[n for n in names if n.endswith(".xhtml")]
        bad=[]
        for n in xhtml:
            try:ET.fromstring(z.read(n))
            except Exception as exc:bad.append((n,str(exc)))
        check("EPUB XHTML well-formed",not bad,str(bad[:2]))
        epub_text="\n".join(z.read(n).decode("utf-8") for n in xhtml).casefold()
        check("EPUB omits production-status disclaimers",not any(x in epub_text for x in production_disclaimers))
        check("EPUB has 18 chapter documents",sum(bool(re.fullmatch(r"chapter\d\d\.xhtml",Path(n).name)) for n in xhtml)==18)
        nav=z.read("OEBPS/nav.xhtml").decode("utf-8")
        check("EPUB navigation includes all chapters and appendices",nav.count("chapter")>=18 and all(f"appendix-{x}" in nav for x in "ABCD") and "#references" in nav)
        check("EPUB includes all source SVGs",sum(n.startswith("OEBPS/images/") and n.endswith(".svg") for n in names)==len(all_figures),str(sum(n.startswith("OEBPS/images/") and n.endswith(".svg") for n in names)))
        check("EPUB declares the store front cover as its cover image",
              any(x.get("properties","")=="cover-image" and x.get("href")=="images/Revision_Handbook_Online_Store_Front_Cover.png" for x in manifest))
        check("EPUB reading order begins with the front cover",
              opf.find(PKG+"spine/"+PKG+"itemref").get("idref")=="cover-page")

def pdf_info(path:Path):
    data=path.read_bytes(); s=data.decode("latin1")
    pages=len(re.findall(r"/Type\s*/Page(?=\s|/|>)",s)); boxes=re.findall(r"/MediaBox\s*\[([^]]+)\]",s)
    return data,s,pages,boxes
interior_page_count=None
if pdf.exists():
    data,s,pages,boxes=pdf_info(pdf)
    interior_page_count=pages
    check("Interior PDF has a valid final page count",pages>0,str(pages))
    check("Interior PDF trim is 6 x 9 inches on every page",len(boxes)==pages and set(boxes)=={"0 0 432 648"},str(sorted(set(boxes))))
    check("Interior PDF pages contain content streams",s.count("/Contents")==pages,f"{s.count('/Contents')} content references")
    check("Interior PDF embeds fonts",s.count("/FontFile")>=1,f"font files={s.count('/FontFile')}")
if cover.exists():
    data,s,pages,boxes=pdf_info(cover)
    cover_width_in=12+.125*2+(interior_page_count or 0)*.002252
    expected_w=cover_width_in*72
    expected_h=9.25*72
    boxok=len(boxes)==1 and len(boxes[0].split())==4 and abs(float(boxes[0].split()[2])-expected_w)<.0001 and abs(float(boxes[0].split()[3])-expected_h)<.0001
    check("Full wrap PDF is one page at exact computed final-page-count dimensions",pages==1 and boxok,str(boxes))
    image=re.search(r"/Subtype\s*/Image\s*/Width\s+(\d+)\s*/Height\s+(\d+)",s)
    dpi_x=int(image.group(1))/cover_width_in if image else 0
    dpi_y=int(image.group(2))/9.25 if image else 0
    image_ok=bool(image) and dpi_x>=300 and dpi_y>=300
    dpi_ok=image_ok
    check("Cover PDF contains one high-resolution full-wrap image",len(re.findall(r"/Subtype\s*/Image",s))==1 and image_ok,(f"{image.group(1)}x{image.group(2)} px" if image else "image dictionary missing"))
    check("Cover artwork raster resolution is at least 300 ppi",dpi_ok,(f"{dpi_x:.2f} x {dpi_y:.2f} ppi" if image else "unavailable"))
if svg_cover.exists():
    try:
        cover_root=ET.parse(svg_cover).getroot()
        cover_text="".join(node.text or "" for node in cover_root.iter() if node.tag.endswith("text"))
        check("Editable full-wrap SVG cover parses",True)
        check("Paperback cover uses requested author credential", "Doctor (Stress Management)" in cover_text)
    except Exception as exc:check("Editable full-wrap SVG cover parses",False,str(exc))

toc_map=Path("TOC_PAGE_MAP_PDF.json")
pdf_text=Path("Revision_Handbook_6x9_Print_Interior_EXTRACTED.txt")
if toc_map.exists() and interior_page_count is not None:
    page_data=__import__("json").loads(toc_map.read_text(encoding="utf-8"))
    required=[f"Chapter {n}" for n in range(1,19)]+[f"Appendix {x}" for x in "ABCD"]+["References"]
    locators=page_data.get("pages",{})
    check("PDF contents page map covers all chapters and back matter",all(k in locators for k in required),str(len(locators)))
    ordered=[locators[k] for k in required if k in locators]
    check("PDF contents locators are in reading order",ordered==sorted(ordered),str(ordered))
    check("PDF page map agrees with final page count",page_data.get("total")==interior_page_count,str(page_data.get("total")))
if pdf_text.exists():
    extracted=pdf_text.read_text(encoding="utf-8")
    check("Print PDF omits production-status disclaimers",not any(x in extracted.casefold() for x in production_disclaimers))
    pages=re.split(r"(?m)^--- PAGE (\d+) ---\s*$",extracted)
    page_text={int(pages[i]):pages[i+1] for i in range(1,len(pages),2)}
    preface_pages=[n for n,t in page_text.items() if re.search(r"(?m)^Preface\s*$",t)]
    actual_ch1=[n for n,t in page_text.items() if n>=4 and "Chapter 1" in t and "Introduction to Geography" in t]
    actual_app_a=[n for n,t in page_text.items() if "Appendix A. Geography formula sheet" in t]
    check("Print PDF contains a single preface before Chapter 1",len(preface_pages)==1 and len(actual_ch1)>=1 and preface_pages[0]<min(actual_ch1),str(preface_pages))
    check("Print PDF chapter sequence precedes the appendices",len(actual_ch1)>=1 and len(actual_app_a)>=1 and min(actual_ch1)<min(actual_app_a),str((actual_ch1,actual_app_a)))
    if toc_map.exists():
        page_data=__import__("json").loads(toc_map.read_text(encoding="utf-8")); locators=page_data.get("pages",{})
        contents=extracted.split("--- PAGE 2 ---",1)[-1].split("--- PAGE 3 ---",1)[0]
        check("Print PDF contents page shows accurate chapter page numbers",all(re.search(rf"Chapter {n}[^\n]*\n{locators.get(f'Chapter {n}', '')}\n",contents) for n in range(1,19)))

overall=all(ok for _,ok,_ in results)
print(f"\nOVERALL: {'PASS' if overall else 'FAIL'} ({sum(ok for _,ok,_ in results)}/{len(results)} checks)")
if not overall:sys.exit(1)
