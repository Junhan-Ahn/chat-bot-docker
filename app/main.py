
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
import json
import os
import sys

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from llama_cpp import Llama, llama_supports_gpu_offload

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR / "app"))

from app.hybrid_search import hybrid_search
from app.topic_search import TOPIC_RULES, article_title, leave_types, topic_name, topic_search
from search_documents import CHUNKS_FILE

MODEL_PATH = (
    PROJECT_DIR
    / "models"
    / "Llama-3.2-3B-Instruct-Q4_K_M.gguf"
)

llm = None
llm_lock = Lock()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global llm

    n_gpu_layers = int(os.environ.get("CHATBOT_N_GPU_LAYERS", "0"))
    model = Llama(
        model_path=str(MODEL_PATH),
        n_ctx=4096,
        n_threads=8,
        n_gpu_layers=n_gpu_layers,
        verbose=False,
    )

    if n_gpu_layers != 0 and not llama_supports_gpu_offload():
        model.close()
        raise RuntimeError("GPU offload was requested but is unavailable to llama.cpp.")

    llm = model
    print(f"Llama RAG 서버 준비 완료 (n_gpu_layers={n_gpu_layers})")
    yield
    llm = None


app = FastAPI(
    title="Seoul Energy RAG Chatbot",
    version="0.2.0",
    lifespan=lifespan,
)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class ChatResponse(BaseModel):
    answer: str
    sources: list


@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": llm is not None}


@app.get("/document")
def document(source: str = Query(min_length=1, max_length=255)):
    try:
        chunks = json.loads(CHUNKS_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="검색 문서가 준비되지 않았습니다.") from None

    sections = [
        {"article": item["article"], "text": item["text"]}
        for item in chunks
        if item["source"] == source
    ]
    if not sections:
        raise HTTPException(status_code=404, detail="현재 검색 데이터에 해당 문서가 없습니다.")
    return {"document": source, "sections": sections}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    topic = topic_name(request.question)
    top_k = len(TOPIC_RULES[topic]) if topic in {"복리후생종류", "사내제도"} else 4
    topic_results = topic_search(request.question, top_k=top_k)
    if topic_results:
        lines = []
        sources = []
        for index, item in enumerate(topic_results, start=1):
            section = " ".join(filter(None, (item.get("article"), article_title(item)))) or "문서 전체"
            lines.append(f"[자료 {index}] {section}")
            sources.append({
                "id": index,
                "document": item["source"],
                "article": item["article"],
                "page": item["page"],
            })
        intro = ["관련 규정과 조항입니다. 아래 출처에서 본문을 확인할 수 있습니다."]
        if topic == "사내제도":
            intro = ["휴가·휴직·교육·출장에 관한 사내 규정입니다. 아래 출처에서 각 조항의 세부 기준을 확인할 수 있습니다."]
        if topic == "복리후생종류":
            intro = ["복리후생규정과 복리후생비 지급기준에서 확인한 항목입니다."]
        if topic in {"공가", "병가", "포상휴가", "청원휴가", "자녀돌봄휴가"} and topic_name(article_title(topic_results[0])) == topic:
            intro = ["[자료 1]", "", topic_results[0]["text"]]
        if topic == "휴직":
            grounds = leave_types(topic_results[0])
            if grounds:
                intro = ["휴직 종류와 신청 사유 [자료 1]", "", *grounds]
        answer = "\n".join([*intro, "", *lines])
        return ChatResponse(answer=answer, sources=sources)

    if llm is None:
        raise HTTPException(
            status_code=503,
            detail="모델이 준비되지 않았습니다.",
        )

    # 1. 사내 문서 검색
    results = hybrid_search(request.question, top_k=3)

    if not results:
        return ChatResponse(
            answer="등록된 사내 문서에서 관련 내용을 찾지 못했습니다.",
            sources=[],
        )

    # 2. 검색 결과를 Llama에 전달
    context_parts = []
    sources = []

    for index, (score, item) in enumerate(results, start=1):
        source = {
            "id": index,
            "document": item["source"],
            "article": item["article"],
            "page": item["page"],
        }
        sources.append(source)

        context_parts.append(
            f"[자료 {index}]\n"
            f"문서: {item['source']}\n"
            f"조항: {item['article']}\n"
            f"내용:\n{item['text'][:1500]}"
        )

    if len(results) == 1:
        return ChatResponse(
            answer=f"관련 조항 [자료 1]\n\n{results[0][1]['text']}",
            sources=sources,
        )

    context = "\n\n".join(context_parts)

    # 3. 문서 근거 중심으로 답변 생성
    system_prompt = (
        "당신은 서울에너지공사 사내 문서 검색 도우미입니다. "
        "반드시 제공된 문서 내용만 근거로 답변하세요. "
        "질문이나 문서 근거만으로 알 수 없는 사실은 단정하지 마세요. "
        "적용 대상을 알 수 없으면 일반 기준부터 안내하고, 예외와 특별 조건은 해당 조건을 명시해 따로 설명하세요. "
        "일반 기준에 자격 요건이나 증빙 예외가 있으면 함께 안내하세요. "
        "조항이나 항 번호를 언급할 때는 원문의 표기를 확인하세요. "
        "답변에는 근거 자료 번호를 [자료 1] 형태로 표시하세요. "
        "한국어로 명확하고 간결하게 답변하세요."
    )

    user_prompt = (
        f"사내 문서:\n{context}\n\n"
        f"질문: {request.question}"
    )

    with llm_lock:
        result = llm.create_chat_completion(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=512,
            temperature=0.1,
        )

    answer = result["choices"][0]["message"]["content"] or ""

    return ChatResponse(
        answer=answer,
        sources=sources,
    )
