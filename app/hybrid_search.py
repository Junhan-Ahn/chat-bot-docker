import re
import sys

from .search_documents import search as keyword_search
from .semantic_search import semantic_search

RANK_OFFSET = 60
KEYWORD_WEIGHT = 1
SEMANTIC_WEIGHT = 2
SEMANTIC_BOOST_LIMIT = 3
MIN_SEMANTIC_SIMILARITY = 0.45

SHORT_QUERIES = {
    "휴가": "휴가제도",
    "몸이아파": "몸이 아파서 회사나오기 힘들어",
    "몸이아파요": "몸이 아파서 회사나오기 힘들어",
}

ARTICLE_QUERY = re.compile(r"제\s*\d+\s*조")
REVISION_SUFFIX = re.compile(r"\s*\((?:개정|제정)[^()]*\)\s*$")
COPY_SUFFIX = re.compile(r"\s*\(\d+\)\s*$")


def duplicate_key(item):
    source = re.sub(r"\.hwp$", "", item["source"], flags=re.IGNORECASE)
    source = COPY_SUFFIX.sub("", source)
    source = REVISION_SUFFIX.sub("", source)
    source = re.sub(r"^서울에너지공사\s+", "", source)
    return (
        re.sub(r"\s+", "", source).casefold(),
        item.get("article"),
        re.sub(r"\s+", "", item["text"]),
    )


def hybrid_search(query, top_k=5):
    if not query.strip() or top_k < 1:
        return []

    shortcut = re.sub(r"\s+", "", query).strip("?!.,？！。")
    query = SHORT_QUERIES.get(shortcut, query)
    candidate_count = max(20, top_k * 4)
    semantic = [
        (score, item)
        for score, item in semantic_search(query, top_k=candidate_count)
        if score >= MIN_SEMANTIC_SIMILARITY
    ]
    if not semantic:
        return []

    keyword = keyword_search(query, top_k=candidate_count)
    candidates = {}
    semantic_ranks = {}
    for _, item in semantic:
        key = duplicate_key(item)
        if key not in semantic_ranks:
            rank = len(semantic_ranks) + 1
            semantic_ranks[key] = rank
            candidates[key] = (SEMANTIC_WEIGHT / (RANK_OFFSET + rank), item)

    explicit_article = bool(ARTICLE_QUERY.search(query))
    seen_keywords = set()
    for _, item in keyword:
        key = duplicate_key(item)
        if key in seen_keywords:
            continue
        seen_keywords.add(key)

        semantic_rank = semantic_ranks.get(key)
        if semantic_rank is None:
            continue
        if not explicit_article and semantic_rank > SEMANTIC_BOOST_LIMIT:
            continue

        score, representative = candidates.get(key, (0.0, item))
        score += KEYWORD_WEIGHT / (RANK_OFFSET + len(seen_keywords))
        candidates[key] = (score, representative)

    return sorted(candidates.values(), key=lambda result: result[0], reverse=True)[:top_k]


def main():
    query = " ".join(sys.argv[1:]).strip()
    if not query:
        raise SystemExit("Usage: python -m app.hybrid_search QUESTION")
    results = hybrid_search(query)
    if not results:
        print("등록된 사내 문서에서 관련 내용을 찾지 못했습니다.")
        return
    for rank, (score, item) in enumerate(results, 1):
        print(f"{rank}. {item['source']} | {item.get('article') or '-'} | RRF {score:.5f}")


if __name__ == "__main__":
    main()
