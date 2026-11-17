"""Local keyword retrieval over article-level chunks; returns (score, chunk) pairs."""
from pathlib import Path
import json
import re
import sys

PROJECT_DIR = Path(__file__).resolve().parent.parent
CHUNKS_FILE = PROJECT_DIR / "data" / "processed" / "chunks.json"
STOPWORDS = {"인사규정", "규정", "내용", "관한", "대해서", "알려줘",
             "설명해줘", "무엇", "어떻게", "있는", "대한", "관련", "조항"}

def tokenize(text):
    words = re.findall(r"[가-힣A-Za-z0-9]+", text.lower())
    keywords = []
    for word in words:
        word = re.sub(r"(에서|에게|으로|에는|부터|까지|에|의|을|를|은|는|이|가)$", "", word)
        if len(word) >= 2 and word not in STOPWORDS:
            keywords.append(word)
    return list(dict.fromkeys(keywords))

def search(query, top_k=3):
    if not CHUNKS_FILE.exists():
        print(f"검색 데이터가 없습니다: {CHUNKS_FILE}")
        return []
    chunks = json.loads(CHUNKS_FILE.read_text(encoding="utf-8"))
    keywords = tokenize(query)
    if not keywords:
        return []
    results = []
    for chunk in chunks:
        body = chunk.get("text", "").lower()
        article = chunk.get("article") or ""
        score = 0
        for keyword in keywords:
            count = body.count(keyword)
            if count:
                score += min(count, 10) * 3
                if keyword in body[:150]:
                    score += 5
        if article and article in re.sub(r"\s+", "", query):
            score += 30
        if score > 0:
            results.append((score, chunk))
    results.sort(key=lambda item: item[0], reverse=True)
    return results[:top_k]

def main():
    query = " ".join(sys.argv[1:]) or "휴직에 관한 규정"
    print("=" * 60)
    print("HWP 문서 검색 테스트")
    print("=" * 60)
    print("질문:", query)
    print("검색 키워드:", tokenize(query))
    results = search(query, top_k=5)
    print(f"\n검색 결과: {len(results)}개")
    for rank, (score, item) in enumerate(results, 1):
        print("\n" + "-" * 60)
        print("순위:", rank)
        print("문서:", item.get("source"))
        print("조항:", item.get("article"))
        print("검색 점수:", score)
        print("본문 미리보기:", item.get("text", "")[:300])
    if not results:
        print("\n관련 조항을 찾지 못했습니다.")

if __name__ == "__main__":
    main()
