"""Step 04: FastAPI + local Llama + keyword RAG for HWP documents."""
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from llama_cpp import Llama

try:
    from .search_documents import search
except ImportError:
    from search_documents import search

ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = ROOT / "models" / "Llama-3.2-3B-Instruct-Q4_K_M.gguf"
llm: Llama | None = None
llm_lock = Lock()

@asynccontextmanager
async def lifespan(app: FastAPI):
    global llm
    if not MODEL_PATH.is_file():
        raise RuntimeError(f"모델 파일이 없습니다: {MODEL_PATH}")
    llm = Llama(model_path=str(MODEL_PATH), n_ctx=4096, n_threads=8,
                n_gpu_layers=0, verbose=False)
    print("Llama RAG 서버 준비 완료")
    try:
        yield
    finally:
        llm = None

app = FastAPI(title="Local HWP RAG Chatbot API", version="0.2.0", lifespan=lifespan)

class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)

class ChatResponse(BaseModel):
    answer: str
    sources: list[dict]

@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": llm is not None}

@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    if llm is None:
        raise HTTPException(status_code=503, detail="모델이 준비되지 않았습니다.")
    results = search(request.question, top_k=3)
    if not results:
        return ChatResponse(answer="등록된 사내 문서에서 관련 내용을 찾지 못했습니다.", sources=[])

    sources = []
    context_parts = []
    for i, (score, item) in enumerate(results, 1):
        sources.append({"id": i, "document": item.get("source"),
                        "article": item.get("article"), "page": item.get("page")})
        context_parts.append(
            f"[자료 {i}]\n문서: {item.get('source')}\n"
            f"조항: {item.get('article')}\n내용:\n{item.get('text', '')[:1500]}"
        )
    context = "\n\n".join(context_parts)
    system_prompt = (
        "당신은 사내 문서 검색 도우미입니다. 제공된 문서 내용만 근거로 한국어로 답변하세요. "
        "근거가 불충분하면 문서에서 확인할 수 없다고 답하세요. "
        "추측하거나 조항 번호를 만들어내지 마세요. "
        "인용은 제공된 자료 번호 [자료 1] 형식으로 표시하세요."
    )
    with llm_lock:
        result = llm.create_chat_completion(
            messages=[{"role": "system", "content": system_prompt},
                      {"role": "user", "content": f"사내 문서:\n{context}\n\n질문: {request.question}"}],
            max_tokens=512, temperature=0.1,
        )
    answer = result["choices"][0]["message"]["content"] or ""
    return ChatResponse(answer=answer, sources=sources)
