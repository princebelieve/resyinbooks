"""Build the illustrated editable Word manuscript with numbered chapters and a live TOC."""
from pathlib import Path
import re
import shutil
import zipfile
from html import escape

BASE = Path(__file__).resolve().parents[2]
WORK = BASE / "Codex_Working_Files" / "Working_Manuscript"
DELIVERY = BASE / "For_Professor"
SOURCE = WORK / "My_First_Book_of_Healthy_Living_Final_Manuscript.md"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"


def clean(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)
    return text.replace("**", "").replace("*", "").replace("“", '"').replace("”", '"').replace("’", "'").replace("—", "-").replace("–", "-")


def para(text="", size=26, bold=False, color=None, align=None, page=False, after=140, style=None):
    ppr = []
    if style:
        ppr.append(f'<w:pStyle w:val="{style}"/>')
    if page:
        ppr.append("<w:pageBreakBefore/>")
    if align:
        ppr.append(f'<w:jc w:val="{align}"/>')
    ppr.append(f'<w:spacing w:after="{after}" w:line="300" w:lineRule="auto"/>')
    color_xml = f'<w:color w:val="{color}"/>' if color else ""
    run_props = f'<w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial"/><w:sz w:val="{size}"/>{"<w:b/>" if bold else ""}{color_xml}</w:rPr>'
    run = f'<w:r>{run_props}<w:t xml:space="preserve">{escape(clean(text), quote=False)}</w:t></w:r>' if text else ""
    return f'<w:p><w:pPr>{"".join(ppr)}</w:pPr>{run}</w:p>'


def toc_field():
    instruction = 'TOC \\t "Chapter Title,1" \\h \\z \\u'
    return (
        '<w:p><w:pPr><w:spacing w:after="120"/></w:pPr>'
        f'<w:fldSimple w:instr="{escape(instruction, quote=True)}">'
        '<w:r><w:t>Update the Contents field in Word to populate chapter page numbers and links.</w:t></w:r>'
        '</w:fldSimple></w:p>'
    )


def image(number: int):
    cx, cy = 4114800, 6172200
    rid = f"rIdImg{number}"
    return (
        f'<w:p><w:pPr><w:pageBreakBefore/><w:jc w:val="center"/></w:pPr><w:r><w:drawing>'
        f'<wp:inline><wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{number}" name="Chapter illustration {number}"/>'
        f'<wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="{A}" noChangeAspect="1"/></wp:cNvGraphicFramePr>'
        f'<a:graphic xmlns:a="{A}"><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        f'<pic:pic xmlns:pic="{PIC}"><pic:nvPicPr><pic:cNvPr id="{number}" name="Chapter_{number:02d}.png"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
        f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
        '</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>'
    )


def page_footer():
    return (
        f'<w:ftr xmlns:w="{W}"><w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        '<w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>'
    )


def main():
    lines = SOURCE.read_text(encoding="utf-8-sig").splitlines()
    divider = next((i for i, line in enumerate(lines) if line.strip() == "---"), -1)
    lines = lines[divider + 1:]
    front = {
        "Copyright", "Dedication", "Preface", "A Note to Parents, Teachers and Caregivers",
        "How to Use This Book", "Contents", "My Healthy Living Pledge",
        "My Weekly Healthy Habits Reflection", "Glossary", "Questions for Revision",
        "References for Adults", "About the Author",
    }
    parts = [
        para("MY FIRST BOOK OF HEALTHY LIVING", 40, True, "167340", "center", after=320),
        para("A Children's Guide to Personal Well-Being, Healthy Habits and Responsible Living", 28, align="center", after=1000),
        para("By Prof. Johnson Agharese Egonmwan", 28, align="center", after=500),
        para("Resyin (NG) Consults", 24, align="center", after=3000),
    ]
    chapter = 0
    chapter_label = ""
    pending_chapter_title = False
    contents_rows = 0
    first_text_after_art = False
    for raw in lines:
        s = raw.strip()
        if not s or s == "---":
            continue
        if contents_rows and re.match(r"^\d{1,2}\.\s", s):
            contents_rows -= 1
            continue
        if s.startswith("# CHAPTER "):
            chapter += 1
            chapter_label = s[2:]
            pending_chapter_title = True
            continue
        if s.startswith("# "):
            parts.append(para(s[2:], 34, True, "0B2C62", page=True, style="FrontHead"))
            continue
        if s.startswith("## "):
            heading = s[3:]
            if heading == "Contents":
                parts.append(para("Contents", 32, True, "0B2C62", page=True, style="FrontHead"))
                parts.append(toc_field())
                contents_rows = 10
                continue
            if pending_chapter_title:
                parts.append(para(f"{chapter_label}: {heading}", 32, True, "0B2C62", align="center", page=True, after=260, style="ChapterTitle"))
                parts.append(image(chapter))
                pending_chapter_title = False
                first_text_after_art = True
                continue
            parts.append(para(heading, 28, True, "0B2C62", page=heading in front, style="FrontHead" if heading in front else "Heading2"))
            continue
        if s.startswith("### "):
            parts.append(para(s[4:], 24, True, "167340", page=first_text_after_art, style="Heading3"))
            first_text_after_art = False
            continue
        if s.startswith("|"):
            cells = [cell.strip() for cell in s.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", cell.replace(" ", "")) for cell in cells):
                continue
            parts.append(para("   |   ".join(cells), 22))
            continue
        if s.startswith(("- ", "* ")):
            s = "•  " + s[2:]
        parts.append(para(s, 26, page=first_text_after_art))
        first_text_after_art = False

    body = "".join(parts)
    doc = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="{W}" xmlns:r="{R}" xmlns:wp="{WP}" xmlns:a="{A}"><w:body>{body}'
        '<w:sectPr><w:footerReference w:type="default" r:id="rId2"/><w:pgSz w:w="8391" w:h="11906"/>'
        '<w:pgMar w:top="720" w:right="760" w:bottom="800" w:left="760" w:header="300" w:footer="500"/></w:sectPr></w:body></w:document>'
    )
    styles = f'''<?xml version="1.0" encoding="UTF-8"?><w:styles xmlns:w="{W}">
      <w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial"/><w:sz w:val="26"/><w:lang w:val="en-GB"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl/></w:pPr></w:pPrDefault></w:docDefaults>
      <w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial"/><w:sz w:val="26"/></w:rPr></w:style>
      <w:style w:type="paragraph" w:styleId="FrontHead"><w:name w:val="Front Matter Heading"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:jc w:val="center"/></w:pPr><w:rPr><w:b/><w:color w:val="0B2C62"/><w:sz w:val="32"/></w:rPr></w:style>
      <w:style w:type="paragraph" w:styleId="ChapterTitle"><w:name w:val="Chapter Title"/><w:basedOn w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:keepLines/><w:outlineLvl w:val="0"/><w:jc w:val="center"/></w:pPr><w:rPr><w:b/><w:color w:val="0B2C62"/><w:sz w:val="32"/></w:rPr></w:style>
      <w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:outlineLvl w:val="1"/></w:pPr><w:rPr><w:b/><w:color w:val="0B2C62"/><w:sz w:val="28"/></w:rPr></w:style>
      <w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:basedOn w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:outlineLvl w:val="2"/></w:pPr><w:rPr><w:b/><w:color w:val="167340"/><w:sz w:val="24"/></w:rPr></w:style>
      <w:style w:type="paragraph" w:styleId="TOC1"><w:name w:val="toc 1"/><w:basedOn w:val="Normal"/><w:pPr><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="6500"/></w:tabs><w:spacing w:after="100"/></w:pPr></w:style>
    </w:styles>'''
    footer = page_footer()
    settings = f'<w:settings xmlns:w="{W}"><w:updateFields w:val="true"/></w:settings>'
    content_types = '''<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
      <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>
      <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
      <Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/><Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>
    </Types>'''
    root_rels = '''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>'''
    rels = [
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>',
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>',
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" Target="settings.xml"/>',
    ]
    for n in range(1, 11):
        rels.append(f'<Relationship Id="rIdImg{n}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/Chapter_{n:02d}.png"/>')
    rel_xml = '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(rels) + "</Relationships>"
    output = DELIVERY / "My_First_Book_of_Healthy_Living_Editable_Manuscript_Revised.docx"
    DELIVERY.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", root_rels)
        z.writestr("word/document.xml", doc)
        z.writestr("word/styles.xml", styles)
        z.writestr("word/footer1.xml", footer)
        z.writestr("word/settings.xml", settings)
        z.writestr("word/_rels/document.xml.rels", rel_xml)
        for n in range(1, 11):
            image_path = DELIVERY / "Illustrations" / f"Chapter_{n:02d}.png"
            z.write(image_path, f"word/media/Chapter_{n:02d}.png")
    print(f"Built {output}; 10 visible chapter headings; refreshable linked Contents field; page-numbered footer.")


if __name__ == "__main__":
    main()
