"""Make a temporary Word-refresh copy that does not auto-update fields on open."""
from pathlib import Path
import zipfile

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "For_Professor" / "Givers_and_Takers_in_Africa_Manuscript_Edit_Indexed.docx"
OUTPUT = PROJECT / "Codex_Working_Files" / "Working_Manuscript" / "Givers_WordRefresh_Working.docx"

with zipfile.ZipFile(SOURCE) as src, zipfile.ZipFile(OUTPUT, "w", zipfile.ZIP_DEFLATED) as dst:
    for name in src.namelist():
        data = src.read(name)
        if name == "word/settings.xml":
            data = data.replace(b'<w:updateFields w:val="true"/>', b'<w:updateFields w:val="false"/>')
        if name == "word/document.xml":
            data = data.replace(b' w:dirty="true"', b' w:dirty="false"')
        dst.writestr(name, data)

print(OUTPUT)
