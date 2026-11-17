"""Extract text from legacy HWP 5 (OLE) files to local JSON. No network calls."""
import json
import re
import struct
import sys
import zlib
from pathlib import Path
import olefile

ROOT = Path(__file__).resolve().parent.parent
INPUT_DIR = ROOT / "data" / "raw"
OUTPUT_DIR = ROOT / "data" / "processed"

def paragraph_text(data):
    """Best-effort HWP UTF-16LE text extraction, skipping HWP control sequences."""
    units = list(struct.unpack("<" + "H" * (len(data) // 2), data[:len(data) // 2 * 2]))
    out = []
    i = 0
    while i < len(units):
        code = units[i]
        if code in (0, 10, 13):
            out.append("\n" if code in (10, 13) else "")
            i += 1
        elif code == 9:
            out.append("\t")
            i += 1
        elif code < 32:
            # HWP extended control characters occupy 8 UTF-16 code units.
            i += 8
        else:
            out.append(chr(code))
            i += 1
    return "".join(out)

def section_paragraphs(data):
    pos = 0
    texts = []
    while pos + 4 <= len(data):
        header = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        tag = header & 0x3FF
        size = (header >> 20) & 0xFFF
        if size == 0xFFF:
            if pos + 4 > len(data):
                break
            size = struct.unpack_from("<I", data, pos)[0]
            pos += 4
        if pos + size > len(data):
            break
        record = data[pos:pos + size]
        pos += size
        if tag == 67:  # HWPTAG_PARA_TEXT
            text = paragraph_text(record).strip()
            if text:
                texts.append(text)
    return texts

def extract(path):
    if not olefile.isOleFile(str(path)):
        raise ValueError("HWP 5 OLE 문서가 아닙니다. HWPX 또는 다른 형식일 수 있습니다.")
    with olefile.OleFileIO(str(path)) as ole:
        if not ole.exists("FileHeader"):
            raise ValueError("FileHeader가 없습니다.")
        header = ole.openstream("FileHeader").read()
        compressed = len(header) > 36 and bool(header[36] & 1)
        sections = sorted(
            (name for name in ole.listdir()
             if len(name) == 2 and name[0] == "BodyText" and name[1].startswith("Section")),
            key=lambda x: int(re.search(r"\d+$", x[1]).group()) if re.search(r"\d+$", x[1]) else 0,
        )
        paragraphs = []
        for name in sections:
            raw = ole.openstream(name).read()
            if compressed:
                raw = zlib.decompress(raw, -15)
            paragraphs.extend(section_paragraphs(raw))
    return {
        "source": path.name,
        "page": None,  # HWP5 text stream does not provide reliable page boundaries
        "text": "\n".join(paragraphs),
    }

def main():
    paths = [Path(p) for p in sys.argv[1:]] if len(sys.argv) > 1 else sorted(INPUT_DIR.glob("*.hwp"))
    if not paths:
        raise SystemExit(f"HWP 파일이 없습니다. {INPUT_DIR}에 넣거나 파일 경로를 인수로 전달하세요.")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for path in paths:
        doc = extract(path)
        target = OUTPUT_DIR / (path.name + ".json")
        target.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"추출: {path.name} -> {target.name} / 글자 수: {len(doc['text'])}")
        print("미리보기:", doc["text"][:200])

if __name__ == "__main__":
    main()
