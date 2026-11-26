"""Fit the supplied reference cover to the paperback wrap with approved copy/photo updates."""
from __future__ import annotations
import base64, struct, sys
from pathlib import Path

TRIM_W = 6.0
TRIM_H = 9.0
BLEED = .125
SPINE_PER_PAGE = .002252
SOURCE = Path("Geography revision handbook for WAEC_NECO.png")
AUTHOR_PHOTO = Path("author_prof.png")


def main():
    if len(sys.argv) < 2:
        raise SystemExit("Usage: build_cover.py FINAL_PAGE_COUNT")
    pages = int(sys.argv[1])
    if pages < 24:
        raise SystemExit("Paperback interior must contain at least 24 pages.")
    for asset in (SOURCE, AUTHOR_PHOTO):
        if not asset.is_file():
            raise SystemExit(f"Missing cover asset: {asset}")
    png = SOURCE.read_bytes()
    if png[:8] != b"\x89PNG\r\n\x1a\n":
        raise SystemExit("Reference cover is not a PNG file.")
    src_w, src_h = struct.unpack(">II", png[16:24])
    if (src_w, src_h) != (1536, 1024):
        raise SystemExit(f"Unexpected cover reference dimensions: {src_w}x{src_h}")
    author = AUTHOR_PHOTO.read_bytes()
    spine = pages * SPINE_PER_PAGE
    width = 2 * TRIM_W + spine + 2 * BLEED
    height = TRIM_H + 2 * BLEED
    U = 100
    H = height * U
    B = BLEED * U
    panel = TRIM_W * U
    sw = spine * U
    x1 = panel + B
    x2 = x1 + sw
    b64 = base64.b64encode(png).decode("ascii")
    photo64 = base64.b64encode(author).decode("ascii")

    # The source artwork remains the full design foundation. Copy corrections
    # use the same locations, colours and hierarchy as the reference.
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width*U:.3f} {H:.3f}" width="{width:.5f}in" height="{height:.3f}in" role="img" aria-labelledby="title desc">
<title id="title">Revision Handbook for WAEC/NECO Geography</title>
<desc id="desc">Paperback cover based on the supplied reference design, with the author photograph supplied by the publisher.</desc>
<defs>
<image id="reference" href="data:image/png;base64,{b64}" x="0" y="0" width="1536" height="1024"/>
<image id="authorphoto" href="data:image/png;base64,{photo64}" x="0" y="0" width="1292" height="1225"/>
</defs>
<svg x="0" y="0" width="{x1:.3f}" height="{H:.3f}" viewBox="0 0 718 1024" preserveAspectRatio="none"><use href="#reference"/>
<!-- Back-cover headline and description retain the reference typography and placement. -->
<rect x="75" y="23" width="565" height="75" fill="#FDFCF2"/>
<g text-anchor="middle" font-family="Arial Narrow,Arial,sans-serif" font-size="29" font-weight="700" fill="#12613B">
<text x="357" y="56">GEOGRAPHY REVISION COMPANION</text>
<text x="357" y="88">FOR WAEC/NECO STUDENTS</text>
</g>
<rect x="48" y="108" width="635" height="76" fill="#FDFCF2"/>
<rect x="48" y="184" width="440" height="29" fill="#FDFCF2"/>
<text x="53" y="129" font-family="Arial,Helvetica,sans-serif" font-size="16" font-weight="700" fill="#D52324">Revision Handbook for WAEC/NECO Geography</text>
<text x="53" y="154" font-family="Arial,Helvetica,sans-serif" font-size="14" fill="#111111">A student-friendly guide to theory and practical Geography,</text>
<text x="53" y="176" font-family="Arial,Helvetica,sans-serif" font-size="14" fill="#111111">with explanations and practice for senior secondary</text>
<text x="53" y="198" font-family="Arial,Helvetica,sans-serif" font-size="14" fill="#111111">school examinations.</text>
<!-- The original author biography and the reference card are retained; only its portrait changes. -->
<image href="data:image/png;base64,{photo64}" x="47" y="759" width="131" height="126" preserveAspectRatio="xMidYMid slice"/>
<rect x="181" y="757" width="484" height="126" fill="#FEFDF9"/>
<text x="188" y="785" font-family="Arial,Helvetica,sans-serif" font-size="16" font-weight="700" fill="#10234B">ABOUT THE AUTHOR</text>
<g font-family="Arial,Helvetica,sans-serif" font-size="12.8" fill="#101010">
<text x="188" y="808">Prof. Johnson A. Egonmwan is an author and public</text>
<text x="188" y="829">administrator. He served as Permanent Secretary and as a</text>
<text x="188" y="850">consultant on public finance management and governance reform.</text>
<text x="188" y="871">His publications include works on public policy and development.</text>
</g>
<!-- Replace the past-question label while retaining the reference icon and layout. -->
<rect x="433" y="649" width="116" height="58" fill="#FDFCF2"/>
<text x="491" y="676" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="10.5" fill="#080808">Original Practice</text>
<text x="491" y="691" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="10.5" fill="#080808">with Answers</text>
<!-- Avoid claiming exhaustive coverage in the reference feature labels. -->
<rect x="69" y="657" width="88" height="49" fill="#FDFCF2"/>
<text x="112" y="677" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="11" fill="#080808">Topic</text>
<text x="112" y="691" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="11" fill="#080808">Coverage</text>
</svg>
<svg x="{x1:.3f}" y="0" width="{sw:.3f}" height="{H:.3f}" viewBox="718 0 73 1024" preserveAspectRatio="none"><use href="#reference"/></svg>
<svg x="{x2:.3f}" y="0" width="{panel+B:.3f}" height="{H:.3f}" viewBox="791 0 745 1024" preserveAspectRatio="none"><use href="#reference"/>
<!-- Replace edition claims and practice labels without changing the front-cover design. -->
<rect x="992" y="0" width="322" height="43" fill="#F4141D"/>
<text x="1153" y="29" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="20" font-weight="700" fill="#FFFFFF">GEOGRAPHY STUDY EDITION</text>
<rect x="875" y="300" width="566" height="54" rx="15" fill="#146137" stroke="#F4EBD6" stroke-width="2"/>
<text x="1158" y="323" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="16.5" font-weight="700" fill="#FFFFFF">ORIGINAL PRACTICE, PRACTICAL MAP WORK</text>
<text x="1158" y="343" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="16" font-weight="700" fill="#FFFFFF">AND MODEL ANSWERS</text>
<circle cx="896" cy="826" r="65" fill="#075B2B" stroke="#E8B817" stroke-width="4"/>
<circle cx="896" cy="826" r="58" fill="none" stroke="#FFFFFF" stroke-width="1.5" stroke-dasharray="3 4"/>
<text x="896" y="801" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="14" font-weight="700" fill="#E7C31C">SS1–SS3</text>
<text x="896" y="821" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="13" font-weight="700" fill="#FFFFFF">GEOGRAPHY</text>
<text x="896" y="841" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="13" font-weight="700" fill="#FFFFFF">REVISION</text>
<text x="896" y="861" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="13" font-weight="700" fill="#FFFFFF">&amp; PRACTICE</text>
<!-- Apply the publisher's requested author credential wording. -->
<rect x="1040" y="900" width="345" height="31" fill="#005025"/>
<text x="1212" y="922" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="16" font-weight="700" fill="#F2C51A">Doctor (Stress Management)</text>
<rect x="1205" y="936" width="158" height="60" fill="#005025"/>
<text x="1284" y="960" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="10.5" fill="#FFFFFF">Original Practice</text>
<text x="1284" y="977" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="10.5" fill="#FFFFFF">&amp; Model Answers</text>
</svg>
<text x="{width*U/2:.3f}" y="{H-3:.1f}" text-anchor="middle" font-family="Arial" font-size="1" fill="#FFFFFF"> </text>
</svg>'''
    Path("Revision_Handbook_Full_Wrap_Cover.svg").write_text(svg, encoding="utf-8")
    cover_html = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>@page{{size:{width:.5f}in {height:.3f}in;margin:0}}html,body{{margin:0;padding:0;width:{width:.5f}in;height:{height:.3f}in;overflow:hidden}}img{{display:block;width:{width:.5f}in;height:{height:.3f}in}}</style></head><body><img src="Revision_Handbook_Full_Wrap_Cover.svg" alt="Full wrap paperback cover"/></body></html>'''
    Path("Revision_Handbook_Cover_Print.html").write_text(cover_html, encoding="utf-8")
    info = (f"Paperback full-wrap specification\nTrim: 6 x 9 in\nPage count: {pages}\nInterior: black ink, white paper\nSpine: {spine:.5f} in (pages x {SPINE_PER_PAGE} in)\nBleed: {BLEED:.3f} in each outside edge\nFull cover: {width:.5f} x {height:.3f} in\nReference artwork: supplied 1536 x 1024 PNG; composition, author panel, publisher imprint and supplied ISBN retained. Author credential wording is Doctor (Stress Management). Portrait replaced with publisher-supplied photo; biography updated using online author and library records.\n")
    Path("COVER_SPECIFICATION.txt").write_text(info, encoding="utf-8")
    print(info, end="")


if __name__ == "__main__":
    main()
