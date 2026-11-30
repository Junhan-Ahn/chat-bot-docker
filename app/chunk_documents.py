
from pathlib import Path
import json
import re

INPUT_DIR = Path(r"D:\AI-Chatbot\data\processed")
OUTPUT_FILE = INPUT_DIR / "chunks.json"

ARTICLE_PATTERN = re.compile(
    r"(?m)^[ \t]*(제\s*\d+\s*조(?:의\s*\d+)?)"
    r"(?=\s|[(（]|$)"
)


def split_articles(text):
    matches = list(ARTICLE_PATTERN.finditer(text))

    if not matches:
        return [{
            "article": None,
            "text": text.strip(),
        }] if text.strip() else []

    chunks = []

    # 첫 번째 조항 앞의 문서 제목·목차 등
    preamble = text[:matches[0].start()].strip()
    if preamble:
        chunks.append({
            "article": None,
            "text": preamble,
        })

    for index, match in enumerate(matches):
        start = match.start()
        end = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(text)
        )

        article_text = text[start:end].strip()

        if article_text:
            chunks.append({
                "article": re.sub(
                    r"\s+", "", match.group(1)
                ),
                "text": article_text,
            })

    return chunks


def main():
    all_chunks = []

    for path in sorted(INPUT_DIR.glob("*.hwp.json")):
        records = json.loads(
            path.read_text(encoding="utf-8")
        )

        for record in records:
            source = record["source"]
            text = record.get("text", "")

            for item in split_articles(text):
                all_chunks.append({
                    "id": len(all_chunks) + 1,
                    "source": source,
                    "article": item["article"],
                    "page": record.get("page"),
                    "text": item["text"],
                })

    OUTPUT_FILE.write_text(
        json.dumps(
            all_chunks,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"생성된 검색 단위: {len(all_chunks)}개")
    print(f"저장 위치: {OUTPUT_FILE}")

    for item in all_chunks[:5]:
        print(
            item["id"],
            item["source"],
            item["article"],
            len(item["text"]),
        )


if __name__ == "__main__":
    main()
