"""Basic structural verification for Chrome/Edge generated PDFs."""
import re, sys, zlib
from pathlib import Path

p=Path(sys.argv[1]); b=p.read_bytes(); s=b.decode("latin1")
pages=len(re.findall(r"/Type\s*/Page(?=\s|/|>)",s))
boxes=re.findall(r"/MediaBox\s*\[([^]]+)\]",s)
print(f"PDF: {p.name}; bytes: {len(b)}; page objects: {pages}; media boxes: {len(boxes)}")
print("Distinct media boxes:",sorted(set(boxes)))
if not b.startswith(b"%PDF-") or pages<1: raise SystemExit("PDF structural validation failed")
# Check for expected visible-text source strings in uncompressed and Flate-compressed PDF streams.
streams=[]
for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream",b,re.S):
    data=match.group(1)
    try: streams.append(zlib.decompress(data))
    except zlib.error: streams.append(data)
joined=b"\n".join(streams)
for needle in (b"Revision Handbook",b"CHAPTER 1",b"CHAPTER 18",b"Appendix A",b"References"):
    print(needle.decode(),"PASS" if needle in joined else "not found as plain token")
