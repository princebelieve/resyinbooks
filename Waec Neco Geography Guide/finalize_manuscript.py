"""Add reviewed front and back matter to the assembled Geography DOCX."""
from __future__ import annotations
import re, sys, zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
NS = {"w": W}
ET.register_namespace("w", W)
ET.register_namespace("r", "http://schemas.openxmlformats.org/officeDocument/2006/relationships")

def q(local: str) -> str: return f"{{{W}}}{local}"

def preserve_ignorable_bindings(data: bytes) -> bytes:
    xml=data.decode("utf-8")
    required={"w14":"http://schemas.microsoft.com/office/word/2010/wordml","wp14":"http://schemas.microsoft.com/office/word/2010/wordprocessingDrawing"}
    match=re.search(r"Ignorable=\"([^\"]*)\"",xml)
    if match:
        missing=[(p,u) for p,u in required.items() if p in match.group(1).split() and f"xmlns:{p}=\"" not in xml]
        root_match=re.search(r"<[^!?][^>]*>",xml)
        if missing and root_match:
            decl="".join(f' xmlns:{p}="{u}"' for p,u in missing)
            xml=xml[:root_match.end()-1]+decl+xml[root_match.end()-1:]
    return xml.encode("utf-8")

def text_of(p: ET.Element) -> str:
    return "".join(t.text or "" for t in p.findall(".//" + q("t"))).strip()

def para(text: str, style="Normal") -> ET.Element:
    p = ET.Element(q("p")); ppr = ET.SubElement(p, q("pPr")); ET.SubElement(ppr, q("pStyle"), {q("val"): style})
    r = ET.SubElement(p, q("r")); t = ET.SubElement(r, q("t")); t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve"); t.text = text
    return p

def heading(text: str, level=1) -> ET.Element:
    return para(text, f"Heading{level}")

def extract_references(notes: str) -> list[str]:
    refs=[]; lines=notes.splitlines()
    for i,line in enumerate(lines):
        m=re.match(r"\s*(\d+)\. \*\*(.+?)\*\*(.*)$",line)
        if not m: continue
        no,title,tail=m.groups(); urls=re.findall(r"https?://\S+",tail)
        detail=re.sub(r"https?://\S+", "", tail).strip().strip(". ")
        if i+1<len(lines): urls += re.findall(r"https?://\S+",lines[i+1])
        item=f"{no}. {title.strip().rstrip('.')}"
        # The bold title is the source title/issuing body. Explanatory prose in
        # this working register records verification status and stays outside
        # the reader-facing bibliography.
        if urls: item += " " + " ".join(u.rstrip(". ") for u in dict.fromkeys(urls))
        item=item.replace("\ufffd","").replace("Djakour. et al.","Djakoure et al.")
        refs.append(re.sub(r"\s+", " ", item))
    return refs

def main():
    if len(sys.argv)<4: raise SystemExit("Usage: finalize_manuscript.py INPUT.docx OUTPUT.docx VERIFICATION_NOTES.md")
    src,dest,notes_path=map(Path,sys.argv[1:4])
    chapter_paths=sorted(Path.cwd().glob("CHAPTER_[0-9][0-9]_COMPLETE.md"))
    if len(chapter_paths)!=18: raise SystemExit(f"Expected 18 chapter sources, found {len(chapter_paths)}")
    with zipfile.ZipFile(src) as zin: files={n:zin.read(n) for n in zin.namelist()}
    root=ET.fromstring(files["word/document.xml"]); body=root.find(q("body")); children=list(body)

    # Correct working title-page and usage copy.
    replacements={
        "REVISION HANDBOOK FOR WAEC/NECO GEOGRAPHY":"Revision Handbook for WAEC/NECO Geography",
        "Use the diagram specifications as a guide to producing accurate labelled artwork.":"Study the labelled figures, then redraw key processes and diagrams from memory.",
    }
    for p in body.findall(q("p")):
        old=text_of(p)
        if old in replacements:
            ts=p.findall(".//"+q("t"))
            if ts: ts[0].text=replacements[old];
            for t in ts[1:]: t.text=""
        elif old.startswith("COMPLETE 18-CHAPTER EDUCATIONAL MANUSCRIPT"):
            ts=p.findall(".//"+q("t"))
            if ts: ts[0].text="Revised senior secondary study and practice edition"
            for t in ts[1:]: t.text=""
        elif old.startswith("Provisional author attribution"):
            body.remove(p)

    # Remove the old short contents list and rebuild it with every chapter and back-matter section.
    ps=body.findall(q("p")); content_idx=next((i for i,p in enumerate(ps) if text_of(p)=="Contents"),None)
    if content_idx is not None:
        start=content_idx+1; end=start
        # Remove the full old contents list, including old appendix/reference labels.
        while end<len(ps) and (text_of(ps[end]).startswith(("Chapter ","Appendix ")) or
                                text_of(ps[end]) in {"References","References and syllabus notes"}): end+=1
        for p in ps[start:end]: body.remove(p)
        insert_at=list(body).index(ps[content_idx])+1
        titles=[]
        for path in chapter_paths:
            first=path.read_text(encoding="utf-8").splitlines()[0]
            m=re.match(r"# Chapter\s+\d+\s+[—-]\s*(.+)",first)
            titles.append(m.group(1).strip() if m else first.lstrip("# "))
        toc=[para(f"Chapter {i}. {title}","ListBullet") for i,title in enumerate(titles,1)]
        toc += [para("Appendix A. Formula sheet","ListBullet"),para("Appendix B. Geography glossary","ListBullet"),para("Appendix C. Figure index","ListBullet"),para("Appendix D. Consolidated answer guide","ListBullet"),para("References","ListBullet")]
        for offset,node in enumerate(toc): body.insert(insert_at+offset,node)

    # Replace all old back matter after Chapter 18 with the clean, ordered version.
    ps=body.findall(q("p"))
    chapter18_idx=next((i for i,p in enumerate(ps) if text_of(p).startswith("CHAPTER 18")),0)
    back_idx=next((i for i,p in enumerate(ps) if i>chapter18_idx and
                   (text_of(p) in {"References and syllabus notes","References"} or
                    text_of(p).startswith("APPENDIX A:") or
                    text_of(p)=="Appendix A. Geography formula sheet")),None)
    if back_idx is not None:
        body_index=list(body).index(ps[back_idx])
        tail_children=list(body)[body_index:]
        for node in tail_children:
            if node.tag==q("sectPr"): continue
            body.remove(node)
    appendix=[]
    def add_h(s,l=1): appendix.append(heading(s,l))
    def add(s,style="Normal"): appendix.append(para(s,style))
    add_h("Appendix A. Geography formula sheet")
    add("Use consistent units before calculating. State the method and units in the final answer.")
    formulas=[
      "Population density = total population ÷ land area (persons per unit area).",
      "Arithmetic population change = births − deaths + immigrants − emigrants.",
      "Crude birth rate = annual live births ÷ mid-year population × 1,000 (per 1,000 population).",
      "Crude death rate = annual deaths ÷ mid-year population × 1,000 (per 1,000 population).",
      "Natural increase rate (per 1,000) = crude birth rate − crude death rate.",
      "Dependency ratio = (population aged 0–14 + population aged 65+) ÷ population aged 15–64 × 100; age bands are stated because conventions can vary.",
      "Ground distance = map distance × representative-fraction denominator, using the same units.",
      "Map distance = ground distance ÷ representative-fraction denominator, using the same units.",
      "Gradient ratio = vertical change : horizontal ground distance, in matching units; simplify to 1:n by dividing both terms by the vertical change. Thus n = horizontal distance ÷ vertical change.",
      "Percentage gradient = (vertical change ÷ horizontal ground distance) × 100%.",
      "Pie-chart sector angle = category value ÷ total value × 360°.",
      "Simple mean of 12 monthly mean temperatures = sum of monthly means ÷ 12; this is an unweighted school calculation.",
      "Annual temperature range = highest monthly mean temperature − lowest monthly mean temperature.",
      "Visible merchandise trade balance = merchandise exports − merchandise imports.",
      "Local solar time difference = longitude difference × 4 minutes per degree; local solar time is later eastward and earlier westward.",
      "Vertical exaggeration = horizontal scale denominator ÷ vertical scale denominator, when the scales use the same units.",
      "Mean = sum of observations ÷ number of observations; range = highest value − lowest value.",
    ]
    for s in formulas:add(s)
    add_h("Appendix B. Geography glossary")
    glossary={
      "Abrasion":"wearing of a surface by particles carried by water, wind, ice or waves.","Afforestation":"establishing trees on land where forest was absent for an extended period.","Aquaculture":"farming aquatic organisms under managed conditions.","Aquifer":"permeable rock or sediment that stores and transmits groundwater.","Bearing":"horizontal angle measured clockwise from a stated north reference.","Biosphere":"parts of Earth where life exists and interacts with other Earth systems.","CBD":"central business district; a town or city area with a concentration of commercial activity.","Climate":"long-term statistics and patterns of weather, described for a stated period and place.","Contour":"line joining points of equal elevation above a stated datum.","Crust":"Earth's outermost solid rocky layer.","Current":"directed movement of water in a river, sea or ocean.","Demography":"statistical study of human populations.","Drainage basin":"land area from which water drains to a common river outlet.","Erosion":"detachment and transport of soil or rock by an agent.","Estuary":"coastal water body where river water mixes with seawater.","Fault":"fracture in rock along which relative displacement has occurred.","GIS":"computer-based system for managing, analysing and displaying geographically referenced information.","Gradient":"vertical change compared with horizontal ground distance.","Hydrosphere":"all Earth's water, including oceans, rivers, lakes, groundwater, ice and water vapour.","Intervisibility":"condition in which two points have an unobstructed line of sight.","Isopleth":"line joining points with equal values, such as equal rainfall.","Karst":"landscape developed mainly by dissolution of soluble rocks.","Latitude":"angular distance north or south of the Equator.","Longitude":"angular distance east or west of the Prime Meridian.","Mass movement":"downslope movement of rock or soil under gravity.","Migration":"movement involving a change in usual place of residence.","Natural increase":"births minus deaths, excluding migration.","Ocean current":"directed movement of ocean water driven by wind, density differences, tides and other forces.","Population density":"average population per unit of area.","Raster":"spatial data represented as a grid of cells or pixels.","Remote sensing":"collecting information about an object or area without direct physical contact, often with airborne or satellite sensors.","Relief":"variations in the height and shape of land.","Representative fraction":"scale written as a ratio between map distance and ground distance in the same units.","Salinity":"concentration of dissolved salts in water.","Settlement":"place where people live and carry out activities.","Soil profile":"vertical section showing soil layers or horizons.","Tectonics":"processes involving the structure and movement of Earth's crustal plates and rocks.","Tide":"regular rise and fall of sea level caused mainly by gravitational interactions involving the Moon and Sun.","Urbanisation":"increase in the proportion of a population living in urban areas.","Vector":"spatial data represented by points, lines and polygons.","Weather":"atmospheric conditions at a place and time.","Weathering":"breakdown or alteration of rock in place.",}
    for term,definition in sorted(glossary.items(),key=lambda x:x[0].lower()): add(f"{term}: {definition}")
    add_h("Appendix C. Figure index")
    for path in chapter_paths:
        lines=path.read_text(encoding="utf-8").splitlines(); ch=re.match(r"# Chapter\s+(\d+)",lines[0]); c=int(ch.group(1))
        for line in lines:
            m=re.match(r"\*Figure\s+(\d+\.\d+)\.\s*(.+?)\*",line)
            if m: add(f"Figure {m.group(1)}. {m.group(2)}")
    add_h("Appendix D. Consolidated answer guide")
    add("This quick key consolidates objective answers. Complete reasoning, worked calculations and model responses appear in the answer section immediately after the practice set in each chapter.")
    for path in chapter_paths:
        lines=path.read_text(encoding="utf-8").splitlines(); title=lines[0].lstrip("# "); add_h(title,2)
        i=next((n for n,line in enumerate(lines) if re.match(r"^#{2,3} Answers(?: and explanations)?$",line)),None)
        if i is None: raise SystemExit(f"No answer section in {path}")
        found=0
        for line in lines[i+1:]:
            if line.startswith("## ") and re.search(r"theory|structured",line,re.I): break
            if line.startswith("### ") and re.search(r"theory",line,re.I): break
            if line.strip() and (re.match(r"^\d+\.\s+[A-D]\s+[—-]",line) or re.match(r"^\*\*\d+\s*[—-]\s*[A-D]",line) or line.startswith("Answers:")):
                add(line); found+=1
        if not found: add("Objective answers and explanations are given in this chapter.")
        add("For structured response, see the complete model answer and marking guidance in this chapter.")
    add_h("References")
    refs=extract_references(notes_path.read_text(encoding="utf-8"))
    if not refs: raise SystemExit("No numbered source entries found in verification notes")
    for ref in refs:add(ref)
    for node in appendix: body.append(node)

    # 6 × 9 in trim; conservative margins for a thick paperback and binding gutter.
    sect=body.find(q("sectPr")); pg=sect.find(q("pgSz")); pg.set(q("w"),"8640"); pg.set(q("h"),"12960")
    mar=sect.find(q("pgMar")); mar.set(q("top"),"936"); mar.set(q("bottom"),"936"); mar.set(q("left"),"1080"); mar.set(q("right"),"720"); mar.set(q("gutter"),"0")
    files["word/document.xml"]=preserve_ignorable_bindings(ET.tostring(root,encoding="utf-8",xml_declaration=True))
    # Set Word's update-fields flag so the page-number field in the existing footer refreshes.
    settings=ET.fromstring(files["word/settings.xml"]); upd=settings.find(q("updateFields"))
    if upd is None: upd=ET.SubElement(settings,q("updateFields"))
    upd.set(q("val"),"true"); files["word/settings.xml"]=preserve_ignorable_bindings(ET.tostring(settings,encoding="utf-8",xml_declaration=True))
    # Update the footer label while preserving the live page-number field.
    if "word/footer1.xml" in files:
        foot=ET.fromstring(files["word/footer1.xml"])
        for t in foot.findall(".//"+q("t")):
            if t.text and "WAEC/NECO Geography Revision Handbook" in t.text: t.text="Revision Handbook for WAEC/NECO Geography  |  "
        files["word/footer1.xml"]=preserve_ignorable_bindings(ET.tostring(foot,encoding="utf-8",xml_declaration=True))
    with zipfile.ZipFile(dest,"w",zipfile.ZIP_DEFLATED) as zout:
        for name,data in files.items(): zout.writestr(name,data)
    print(f"Created {dest}; appended formula sheet, {len(glossary)} terms, {sum(1 for x in appendix if text_of(x).startswith('Figure '))} figure entries, 18 objective keys, and {len(refs)} references.")

if __name__=="__main__": main()
