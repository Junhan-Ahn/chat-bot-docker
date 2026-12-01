
from pathlib import Path
import json
import re
import sys

# 프로젝트 경로
PROJECT_DIR = Path(__file__).resolve().parent.parent

# HWP 문서에서 추출한 조항별 JSON
CHUNKS_FILE = PROJECT_DIR / "data" / "processed" / "chunks.json"

# 검색에서 제외할 일반적인 질문 표현
STOPWORDS = {
    "인사규정",
    "규정",
    "내용",
    "관한",
    "대해서",
    "알려줘",
    "설명해줘",
    "무엇",
    "어떻게",
    "있는",
    "대한",
    "관련",
    "조항",
}


def tokenize(text):
    """질문을 검색어로 분리하고 조사 제거"""

    words = re.findall(
        r"[가-힣A-Za-z0-9]+",
        text.lower()
    )

    keywords = []

    for word in words:
        if word in {"휴가", "휴가제도"}:
            keywords.append("휴가")
            continue
        # 한국어 조사 제거
        word = re.sub(
            r"(에서|에게|으로|에는|부터|까지|에|의|을|를|은|는|이|가)$",
            "",
            word,
        )

        if len(word) < 2:
            continue

        if word in STOPWORDS:
            continue

        keywords.append(word)

    return list(dict.fromkeys(keywords))


def search(query, top_k=3):
    """질문과 관련된 HWP 조항 검색"""

    if not CHUNKS_FILE.exists():
        print(f"검색 데이터가 없습니다: {CHUNKS_FILE}")
        return []

    with open(CHUNKS_FILE, "r", encoding="utf-8") as f:
        chunks = json.load(f)

    keywords = tokenize(query)

    if not keywords:
        return []

    results = []

    for chunk in chunks:
        text = chunk.get("text", "").lower()
        article = chunk.get("article") or ""

        score = 0

        # 핵심 키워드가 포함된 횟수 계산
        for keyword in keywords:
            count = text.count(keyword)

            if count > 0:
                score += min(count, 10) * 3

                # 조항 앞부분에 등장하면 가중치 부여
                if keyword in text[:150]:
                    score += 5

        # 조항 번호를 직접 질문한 경우
        normalized_query = re.sub(r"\s+", "", query)

        if article and article in normalized_query:
            score += 30

        if score > 0:
            results.append((score, chunk))

    # 검색 점수 높은 순으로 정렬
    if re.sub(r"\s+", "", query) in {"휴가", "휴가제도"}:
        # General leave questions should use the latest dated employment rules.
        employment_rules = []
        for score, item in results:
            match = re.fullmatch(
                r"(?:서울에너지공사\s+)?취업규칙\s*\(개정\s+(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.\s*\)\.hwp",
                item["source"],
                re.IGNORECASE,
            )
            if match:
                employment_rules.append((tuple(map(int, match.groups())), score, item))

        if employment_rules:
            latest = max(date for date, _, _ in employment_rules)
            results = [(score, item) for date, score, item in employment_rules if date == latest]

    results.sort(
        key=lambda item: item[0],
        reverse=True
    )

    return results[:top_k]


def main():
    """PowerShell에서 직접 실행할 때 사용"""

    query = " ".join(sys.argv[1:]) or "휴직에 관한 규정"

    print("=" * 60)
    print("HWP 문서 검색 테스트")
    print("=" * 60)

    print(f"질문: {query}")
    print(f"검색 키워드: {tokenize(query)}")

    results = search(query, top_k=5)

    print(f"\n검색 결과: {len(results)}개")

    for rank, (score, item) in enumerate(results, start=1):
        print("\n" + "-" * 60)
        print(f"순위: {rank}")
        print(f"문서: {item.get('source')}")
        print(f"조항: {item.get('article')}")
        print(f"검색 점수: {score}")
        print("본문 미리보기:")
        print(item.get("text", "")[:300])

    if not results:
        print("\n관련 조항을 찾지 못했습니다.")


if __name__ == "__main__":
    main()
