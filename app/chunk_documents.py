"""Split locally extracted HWP JSON documents into article-level chunks."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
OUT = PROCESSED / "chunks.json"
ARTICLE = re.compile(r"(?m)^[ \t]*(제\s*\d+\s*조(?:의\s*\d+)?)(?=\s|[(（]|$)")

def split_articles(doc):
    text = doc.get("text", "")
    matches = list(ARTICLE.finditer(text))
    if not matches:
        return [{"id": f"{doc['source']}:0", "source": doc["source"],
                 "article": None, "page": doc.get("page"), "text": text.strip()}] if text.strip() else []
    chunks = []
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        content = text[match.start():end].strip()
        if content:
            chunks.append({
                "id": f"{doc['source']}:{i+1}",
                "source": doc["source"],
                "article": re.sub(r"\s+", "", match.group(1)),
                "page": doc.get("page"),
                "text": content,
            })
    return chunks

def main():
    documents = sorted(p for p in PROCESSED.glob("*.hwp.json"))
    if not documents:
        raise SystemExit("추출된 *.hwp.json 파일이 없습니다. extract_hwp.py를 먼저 실행하세요.")
    chunks = []
    for path in documents:
        doc = json.loads(path.read_text(encoding="utf-8"))
        chunks.extend(split_articles(doc))
    OUT.write_text(json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"문서 {len(documents)}개 / 조항 {len(chunks)}개 -> {OUT}")

if __name__ == "__main__":
    main()
