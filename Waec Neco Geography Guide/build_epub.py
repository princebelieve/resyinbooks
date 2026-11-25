"""Build an EPUB 3 study edition from the reviewed Markdown and DOCX back matter."""
from __future__ import annotations
import html, json, re, sys, zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

W="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
CHAPTERS=sorted(Path.cwd().glob("CHAPTER_[0-9][0-9]_COMPLETE.md"))

def inline(s: str) -> str:
    s=html.escape(s,quote=False)
    s=re.sub(r"\*\*(.+?)\*\*",r"<strong>\1</strong>",s)
    s=re.sub(r"\*(.+?)\*",r"<em>\1</em>",s)
    # Match complete escaped URLs: the old character class excluded literal
    # letters from the HTML entity spellings and silently truncated targets.
    s=re.sub(r"(https?://[^\s<>]+)",r'<a href="\1">\1</a>',s)
    return s

def chapter_xhtml(path:Path,index:int)->tuple[str,str]:
    lines=path.read_text(encoding="utf-8").splitlines(); title=lines[0].lstrip("# ")
    out=[f'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="en"><head><title>{html.escape(title)}</title><link rel="stylesheet" type="text/css" href="style.css"/></head><body><section epub:type="chapter" id="chapter{index:02}"><h1>{html.escape(title)}</h1>']
    in_ul=False; in_ol=False; in_table=False; rows=[]
    def close_lists():
        nonlocal in_ul,in_ol
        if in_ul:out.append("</ul>");in_ul=False
        if in_ol:out.append("</ol>");in_ol=False
    for line in lines[1:]:
        line=line.strip()
        if not line:
            close_lists()
            if in_table:
                out.append("<table><tbody>"+"".join(rows)+"</tbody></table>"); rows.clear(); in_table=False
            continue
        image=re.match(r"!\[(.*?)\]\((.*?)\)",line)
        if image:
            close_lists(); alt,src=image.groups(); name=Path(src).name
            out.append(f'<figure><img src="images/{html.escape(name)}" alt="{html.escape(alt,quote=True)}"/></figure>');continue
        if line.startswith("|") and line.endswith("|"):
            close_lists();in_table=True
            cells=[c.strip() for c in line.strip("|").split("|")]
            if all(re.fullmatch(r"[-: ]+",c or " ") for c in cells):continue
            tag="th" if not rows else "td"
            rows.append("<tr>"+"".join(f"<{tag}>{inline(c)}</{tag}>" for c in cells)+"</tr>");continue
        if line.startswith("# "):
            close_lists();out.append(f"<h2>{inline(line[2:])}</h2>");continue
        if line.startswith("## "):
            close_lists();out.append(f"<h2>{inline(line[3:])}</h2>");continue
        if line.startswith("### "):
            close_lists();out.append(f"<h3>{inline(line[4:])}</h3>");continue
        if line.startswith("#### "):
            close_lists();out.append(f"<h4>{inline(line[5:])}</h4>");continue
        if line.startswith("- "):
            if not in_ul:close_lists();out.append("<ul>");in_ul=True
            out.append(f"<li>{inline(line[2:])}</li>");continue
        close_lists()
        if re.match(r"^\*Figure\s+\d+\.\d+\.",line):
            out.append(f'<p class="caption">{inline(line.strip("*"))}</p>')
        else:out.append(f"<p>{inline(line)}</p>")
    close_lists()
    if in_table:out.append("<table><tbody>"+"".join(rows)+"</tbody></table>")
    out.append("</section></body></html>")
    return f"chapter{index:02}.xhtml", "\n".join(out)

def main():
    if len(sys.argv)<3:raise SystemExit("Usage: build_epub.py MASTER_FINAL_DRAFT.docx OUTPUT.epub")
    master,outfile=Path(sys.argv[1]),Path(sys.argv[2])
    if len(CHAPTERS)!=18:raise SystemExit(f"Expected 18 chapter sources, found {len(CHAPTERS)}")
    with zipfile.ZipFile(master) as z:
        root=ET.fromstring(z.read("word/document.xml"))
    ps=root.findall(".//"+W+"body/"+W+"p"); back=[]; started=False
    for p in ps:
        text="".join(t.text or "" for t in p.findall(".//"+W+"t")).strip()
        style=p.find("./"+W+"pPr/"+W+"pStyle"); sval=style.get(W+"val","") if style is not None else ""
        # The contents page also lists Appendix A. Formula sheet. Begin the
        # back matter only at the actual level-one appendix heading, after
        # the 18 chapter documents, so the preface and body are not duplicated.
        if sval.startswith("Heading1") and text == "Appendix A. Geography formula sheet":started=True
        if not started or not text:continue
        if sval.startswith("Heading1"):
            ident=""
            if text.startswith("Appendix "): ident=f' id="appendix-{text[9]}"'
            elif text=="References": ident=' id="references"'
            back.append(f"<h1{ident}>{inline(text)}</h1>")
        elif sval.startswith("Heading2"):back.append(f"<h2>{inline(text)}</h2>")
        elif sval.startswith("Heading3"):back.append(f"<h3>{inline(text)}</h3>")
        else:back.append(f"<p>{inline(text)}</p>")
    if not back:raise SystemExit("Back matter not found in DOCX")
    title="Revision Handbook for WAEC/NECO Geography"
    map_file=Path("TOC_PAGE_MAP_PDF.json")
    page_map=json.loads(map_file.read_text(encoding="utf-8"))["pages"] if map_file.exists() else {}
    nav=[f'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="en"><head><title>Contents</title><link rel="stylesheet" type="text/css" href="style.css"/></head><body><nav epub:type="toc" id="toc"><h1>Contents</h1><ol><li><a href="cover.xhtml">Front cover</a></li><li><a href="title.xhtml">Title page</a></li>']
    files={}; manifest=[]; spine=[]; print_chapters=[]; toc_links=[]
    for i,path in enumerate(CHAPTERS,1):
        name,content=chapter_xhtml(path,i); files["OEBPS/"+name]=content.encode("utf-8")
        print_chapters.append(content[content.find("<section"):content.rfind("</body>")].replace("images/", ""))
        chap_title=path.read_text(encoding="utf-8").splitlines()[0].lstrip("# ")
        nav.append(f'<li><a href="{name}">{html.escape(chap_title)}</a></li>')
        toc_links.append(f'<li><a href="#chapter{i:02}"><span>{html.escape(chap_title)}</span><span class="page-number">{page_map.get(f"Chapter {i}", "")}</span></a></li>')
        manifest.append(f'<item id="ch{i}" href="{name}" media-type="application/xhtml+xml"/>');spine.append(f'<itemref idref="ch{i}"/>')
    files["OEBPS/backmatter.xhtml"]=(f'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="en"><head><title>Appendices and references</title><link rel="stylesheet" type="text/css" href="style.css"/></head><body><section epub:type="backmatter">'+"\n".join(back)+"</section></body></html>").encode("utf-8")
    nav.append('<li>Appendices and references<ol><li><a href="backmatter.xhtml#appendix-A">Appendix A. Formula sheet</a></li><li><a href="backmatter.xhtml#appendix-B">Appendix B. Geography glossary</a></li><li><a href="backmatter.xhtml#appendix-C">Appendix C. Figure index</a></li><li><a href="backmatter.xhtml#appendix-D">Appendix D. Consolidated answer guide</a></li><li><a href="backmatter.xhtml#references">References</a></li></ol></li></ol></nav></body></html>')
    files["OEBPS/nav.xhtml"]="\n".join(nav).encode("utf-8")
    cover_path=Path("Revision_Handbook_Online_Store_Front_Cover.png")
    if not cover_path.is_file(): raise SystemExit("Online-store front-cover PNG is required to build the EPUB cover.")
    files["OEBPS/images/Revision_Handbook_Online_Store_Front_Cover.png"]=cover_path.read_bytes()
    files["OEBPS/cover.xhtml"]=(f'<html xmlns="http://www.w3.org/1999/xhtml" lang="en"><head><title>Front cover</title><link rel="stylesheet" type="text/css" href="style.css"/></head><body class="coverpage"><img src="images/Revision_Handbook_Online_Store_Front_Cover.png" alt="Front cover of Revision Handbook for WAEC/NECO Geography"/></body></html>').encode("utf-8")
    files["OEBPS/title.xhtml"]=(f'<html xmlns="http://www.w3.org/1999/xhtml" lang="en"><head><title>{title}</title><link rel="stylesheet" type="text/css" href="style.css"/></head><body><section class="title"><h1>{title}</h1><p>Senior Secondary Study and Practice Edition</p><p>Prof. Johnson Agharese Egonmwan</p></section></body></html>').encode("utf-8")
    style='body{font-family:serif;line-height:1.45;margin:5%;}h1{font-size:1.65em;color:#163d38;}h2{font-size:1.25em;color:#235c50;margin-top:1.3em;}h3{font-size:1.1em;}p{orphans:2;widows:2;}figure{text-align:center;margin:1em 0;}figure img{max-width:100%;height:auto;} .caption{font-size:.9em;text-align:center;font-style:italic;}table{border-collapse:collapse;width:100%;font-size:.9em;}td,th{border:1px solid #777;padding:.3em;}.title{text-align:center;margin:25% 5%;}.note{font-size:.8em;}'
    style += '.coverpage{margin:0;padding:0;text-align:center}.coverpage img{display:block;width:auto;max-width:100%;max-height:100vh;object-fit:contain;margin:0 auto;}'
    files["OEBPS/style.css"]=style.encode("utf-8")
    img_names=sorted({Path(m.group(1)).name for p in CHAPTERS for m in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)",p.read_text(encoding="utf-8"))})
    for n,img in enumerate(img_names,1):
        files["OEBPS/images/"+img]=(Path.cwd()/img).read_bytes();manifest.append(f'<item id="img{n}" href="images/{html.escape(img)}" media-type="image/svg+xml"/>')
    files["OEBPS/backmatter.xhtml"]
    manifest += ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>','<item id="cover-page" href="cover.xhtml" media-type="application/xhtml+xml"/>','<item id="cover-image" href="images/Revision_Handbook_Online_Store_Front_Cover.png" media-type="image/png" properties="cover-image"/>','<item id="title" href="title.xhtml" media-type="application/xhtml+xml"/>','<item id="back" href="backmatter.xhtml" media-type="application/xhtml+xml"/>','<item id="css" href="style.css" media-type="text/css"/>']
    spine.insert(0,'<itemref idref="cover-page"/>');spine.insert(1,'<itemref idref="title"/>');spine.append('<itemref idref="back"/>')
    opf=f'''<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="en"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="bookid">urn:uuid:0f31578d-3c60-46b1-9064-19506f89bb74</dc:identifier><dc:title>{title}</dc:title><dc:creator>Prof. Johnson Agharese Egonmwan</dc:creator><dc:language>en-NG</dc:language><meta property="dcterms:modified">2026-11-23T00:00:00Z</meta><meta property="belongs-to-collection" id="series">WAEC/NECO Geography Revision</meta><meta refines="#series" property="collection-type">study guide</meta></metadata><manifest>{''.join(manifest)}</manifest><spine>{''.join(spine)}</spine></package>'''
    files["OEBPS/content.opf"]=opf.encode("utf-8")
    files["META-INF/container.xml"]=b'<?xml version="1.0"?><container xmlns="urn:oasis:names:tc:opendocument:xmlns:container" version="1.0"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>'
    # Single-file print HTML, using the same chapter and back-matter content and local SVG assets.
    for key, href, label in [
        ("Appendix A", "#appendix-A", "Appendix A. Formula sheet"),
        ("Appendix B", "#appendix-B", "Appendix B. Geography glossary"),
        ("Appendix C", "#appendix-C", "Appendix C. Figure index"),
        ("Appendix D", "#appendix-D", "Appendix D. Consolidated answer guide"),
        ("References", "#references", "References"),
    ]:
        toc_links.append(f'<li><a href="{href}"><span>{label}</span><span class="page-number">{page_map.get(key, "")}</span></a></li>')
    front=['<section class="titlepage"><h1>Revision Handbook for WAEC/NECO Geography</h1><p class="subtitle">Senior Secondary Study and Practice Edition</p><p>Prof. Johnson Agharese Egonmwan</p></section>',
           '<section class="contents"><h1>Contents</h1><ol>'+''.join(toc_links)+'</ol></section>']
    # Keep the verified preface and use instructions from the editable master.
    mns={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with zipfile.ZipFile(master) as z: mroot=ET.fromstring(z.read("word/document.xml"))
    frontpars=[]; take=False
    for p in mroot.findall(".//w:body/w:p",mns):
        t="".join(x.text or "" for x in p.findall(".//w:t",mns)).strip()
        if t=="Preface": take=True
        if t=="CHAPTER 1": break
        if not take or not t: continue
        st=p.find("./w:pPr/w:pStyle",mns); sval=st.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val","") if st is not None else ""
        if sval=="Heading1": frontpars.append(f"<h2>{inline(t)}</h2>")
        elif sval.startswith("ListNumber"): frontpars.append(f"<p>{inline(t)}</p>")
        else: frontpars.append(f"<p>{inline(t)}</p>")
    front.append('<section class="preface">'+"\n".join(frontpars)+'</section>')
    back_print="\n".join(back)
    for letter in "ABCD": back_print=back_print.replace(f"<h1>Appendix {letter}.",f'<h1 id="appendix-{letter}">Appendix {letter}.')
    back_print=back_print.replace("<h1>References</h1>",'<h1 id="references">References</h1>')
    print_css='''@page{size:6in 9in;margin:.65in .5in .65in .75in;@bottom-center{content:counter(page);font:8pt Georgia;color:#555;}}*{box-sizing:border-box}body{font-family:Georgia,"Times New Roman",serif;font-size:10pt;line-height:1.28;color:#182620;margin:0}h1{font-size:18pt;color:#173b35;line-height:1.12;margin:0 0 14pt}h2{font-size:14pt;color:#245d51;margin:16pt 0 7pt;break-after:avoid}h3{font-size:11.5pt;margin:12pt 0 5pt;break-after:avoid}h4{font-size:10.5pt;margin:10pt 0 4pt;break-after:avoid}p{margin:0 0 6pt;text-align:justify;orphans:2;widows:2}ul,ol{margin:3pt 0 8pt;padding-left:20pt}li{margin:2pt 0}a{color:#173b35;text-decoration:none}.titlepage{height:7.6in;display:flex;flex-direction:column;justify-content:center;text-align:center;break-after:page}.titlepage h1{font-size:26pt}.titlepage .subtitle{font-size:14pt;text-align:center}.contents{break-after:page}.contents li{font-size:9.5pt;margin:3pt 0}.preface{break-after:page}.preface h2{font-size:17pt;margin-top:0}.caption{text-align:center;font-size:8.5pt;font-style:italic;margin:4pt 0 12pt}figure{break-inside:avoid;text-align:center;margin:8pt auto}figure img{max-width:100%;max-height:3.75in;object-fit:contain}table{border-collapse:collapse;width:100%;font-size:9pt}td,th{border:.5pt solid #555;padding:3pt}section[epub\\:type="chapter"]{break-before:page}section[epub\\:type="chapter"]>h1{font-size:20pt}section>h1[id^="appendix"]{break-before:page}'''
    print_css += '.contents a{display:flex;justify-content:space-between;gap:8pt}.contents .page-number{padding-left:8pt}'
    print_html='<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"/><title>Revision Handbook for WAEC/NECO Geography</title><style>'+print_css+'</style></head><body>'+"\n".join(front)+"\n".join(print_chapters)+back_print+'</body></html>'
    Path("Revision_Handbook_Print.html").write_text(print_html,encoding="utf-8")
    with zipfile.ZipFile(outfile,"w") as z:
        z.writestr("mimetype",b"application/epub+zip",compress_type=zipfile.ZIP_STORED)
        for name,data in files.items():z.writestr(name,data,compress_type=zipfile.ZIP_DEFLATED)
    print(f"Created {outfile} with {len(CHAPTERS)} chapters, {len(img_names)} SVG illustrations, and appendices/references.")

if __name__=="__main__":main()

