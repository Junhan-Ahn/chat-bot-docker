import json
import re
import sys
from pathlib import Path

from .search_documents import CHUNKS_FILE

INTERNAL_POLICY_QUESTION = "휴가 휴직 교육 출장 4가지에 대해서 알려줘"

# Ordered document titles and article headings for standalone topic queries.
TOPIC_RULES = {
    "인사제도": (
        ("인사규정", "목적"),
        ("인사규정 시행내규", "채용계획의 수립"),
        ("인사규정 시행내규", "직원의 승진"),
        ("인사규정", "근무성적평정"),
    ),
    "근태": (
        ("취업규칙", "출근 및 퇴근"),
        ("취업규칙", "지각 및 조퇴"),
        ("지각·조퇴 및 헌혈 공가 관리 기준", "지각·조퇴 관리"),
    ),
    "휴가": (
        ("취업규칙", "연차유급휴가"),
        ("취업규칙", "특별유급휴가"),
        ("취업규칙", "병가"),
    ),
    "공가": (
        ("취업규칙", "공가"),
        ("지각·조퇴 및 헌혈 공가 관리 기준", "헌혈 공가"),
    ),
    "병가": (("취업규칙", "병가"),),
    "포상휴가": (("취업규칙", "포상휴가"),),
    "청원휴가": (("취업규칙", "청원휴가"),),
    "자녀돌봄휴가": (("취업규칙", "자녀돌봄휴가"),),
    "육아시간": (
        ("취업규칙", "육아 시간"),
        ("육아시간 운영에 관한 업무처리기준", None),
    ),
    "휴직": (
        ("인사규정", "휴직 및 휴직기간"),
        ("인사규정", "휴직의 효력"),
        ("취업규칙", "육아휴직"),
    ),
    "교육": (
        ("인사규정", "교육훈련"),
        ("취업규칙", "교육훈련"),
    ),
    "복리후생": (
        ("복리후생규정", "적용대상"),
        ("복리후생규정", "후생비 지급"),
        ("복리후생비 지급기준", "적용범위"),
    ),
    "복리후생종류": (
        ("복리후생규정", "안전 및 건강관리"),
        ("복리후생규정", "정기건강진단"),
        ("복리후생규정", "의료시설"),
        ("복리후생규정", "보험가입"),
        ("복리후생규정", "체육활동 지원"),
        ("복리후생규정", "후생비 지급"),
        ("복리후생규정", "복지시설의 운영"),
        ("복리후생규정", "피복지급"),
        ("복리후생규정", "재해보상"),
        ("복리후생규정", "재해부조"),
        ("복리후생비 지급기준", "급식보조비"),
        ("복리후생비 지급기준", "자가운전지원비"),
        ("복리후생비 지급기준", "교통보조비"),
        ("복리후생비 지급기준", "직책수행비"),
        ("복리후생비 지급기준", "하계휴가비"),
    ),
    "사내제도": (
        ("취업규칙", "연차유급휴가"),
        ("취업규칙", "특별유급휴가"),
        ("인사규정", "휴직 및 휴직기간"),
        ("인사규정", "휴직의 효력"),
        ("인사규정", "교육훈련"),
        ("취업규칙", "교육훈련"),
        ("취업규칙", "출장"),
        ("여비규정", "국내여비 지급기준"),
        ("공무국외출장규정", "공무국외출장 허가"),
    ),
    "회사사규": (
        ("사규 외 내부규칙 제·개정 기준", "적용범위"),
        ("취업규칙", "목적"),
        ("인사규정", "목적"),
    ),
}

REVISION = re.compile(r"\s*\((?:개정|제정)\s*(\d{4})\s*\.\s*(\d{1,2})\s*\.\s*(\d{1,2})\.?\s*\)$")
COPY_SUFFIX = re.compile(r"\s*\(\d+\)$")
HEADING = re.compile(r"^\s*제\s*\d+\s*조(?:\s*의\s*\d+)?\s*[(（]([^）)\r\n]+)[）)]")


def article_title(item):
    heading = HEADING.match(item["text"])
    return heading.group(1) if heading else ""


def normalize_label(value):
    return re.sub(r"\s+", "", value).replace("․", "·")


def source_details(source):
    name = COPY_SUFFIX.sub("", Path(source).stem)
    name = re.sub(r"^서울에너지공사\s+", "", name)
    revision = REVISION.search(name)
    if revision:
        return normalize_label(name[:revision.start()]), tuple(map(int, revision.groups()))
    return normalize_label(name), (0, 0, 0)


def topic_name(query):
    label = normalize_label(query).strip("?!.,？！。")
    if label == normalize_label(INTERNAL_POLICY_QUESTION):
        return "사내제도"
    return "휴직" if label == "휴직종류" else label


def leave_types(item):
    """Return the numbered grounds from the cited leave article."""
    if normalize_label(article_title(item)) != "휴직및휴직기간":
        return []
    body = HEADING.sub("", item["text"], count=1)
    groups = re.split(r"(?m)^\s*([①②③④⑤])", body)
    lines = []
    for number, body in zip(groups[1::2], groups[2::2]):
        grounds = re.findall(r"(?m)^\s*(\d+)\.\s*([^\r\n]+)", body)
        if not grounds:
            continue
        heading = {"①": "휴직을 명하는 사유", "②": "휴직을 신청하는 사유"}.get(number)
        if heading:
            lines.append(f"{number} {heading}")
            for index, text in grounds:
                reason = re.split(r"\s*:\s*", text, maxsplit=1)[0]
                lines.append(f"  {index}. {reason.rstrip()}")
    return lines


def topic_search(query, top_k=3):
    rules = TOPIC_RULES.get(topic_name(query))
    if not rules or top_k < 1:
        return []

    ordered_keys = [(normalize_label(source), normalize_label(title) if title is not None else None) for source, title in rules]
    wanted = set(ordered_keys)
    matches = {}
    chunks = json.loads(CHUNKS_FILE.read_text(encoding="utf-8"))

    for item in chunks:
        title = article_title(item)
        if not title and item.get("article"):
            continue
        source, date = source_details(item["source"])
        key = (source, normalize_label(title) if title else None)
        if key in wanted and (key not in matches or date > matches[key][0]):
            matches[key] = (date, item)

    return [matches[key][1] for key in ordered_keys if key in matches][:top_k]


def main():
    topics = sys.argv[1:] or TOPIC_RULES
    for topic in topics:
        print(f"\n=== {topic} ===")
        results = topic_search(topic)
        if not results:
            print("결과 없음")
        for rank, item in enumerate(results, 1):
            section = " ".join(filter(None, (item.get("article"), article_title(item)))) or "문서 전체"
            print(f"{rank}. {item['source']} | {section}")
        if results and topic_name(topic) == "휴직":
            print("\n".join(leave_types(results[0])))


if __name__ == "__main__":
    main()
