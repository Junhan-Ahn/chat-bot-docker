
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
import json
import sys

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from llama_cpp import Llama

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR / "app"))

from search_documents import CHUNKS_FILE, search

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

    llm = Llama(
        model_path=str(MODEL_PATH),
        n_ctx=4096,
        n_threads=8,
        n_gpu_layers=0,
        verbose=False,
    )

    print("Llama RAG 서버 준비 완료")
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
    if llm is None:
        raise HTTPException(
            status_code=503,
            detail="모델이 준비되지 않았습니다.",
        )

    # 1. 사내 문서 검색
    results = search(request.question, top_k=3)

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

    context = "\n\n".join(context_parts)

    # 3. 문서 근거 중심으로 답변 생성
    system_prompt = (
        "당신은 서울에너지공사 사내 문서 검색 도우미입니다. "
        "반드시 제공된 문서 내용만 근거로 답변하세요. "
        "문서에 없는 내용은 추측하지 마세요. "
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
