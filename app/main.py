"""Step 03: local FastAPI + llama-cpp-python CPU chat API."""
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from llama_cpp import Llama

MODEL_PATH = Path(r"D:\AI-Chatbot\models\Llama-3.2-3B-Instruct-Q4_K_M.gguf")
llm: Llama | None = None
llm_lock = Lock()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global llm
    if not MODEL_PATH.is_file():
        raise RuntimeError(f"모델 파일이 없습니다: {MODEL_PATH}")
    print("Llama 모델 로딩 중...")
    llm = Llama(
        model_path=str(MODEL_PATH),
        n_ctx=2048,
        n_threads=8,
        n_gpu_layers=0,
        verbose=False,
    )
    print("Llama 모델 로딩 완료")
    try:
        yield
    finally:
        llm = None


app = FastAPI(
    title="Local Llama Chatbot API",
    version="0.1.0",
    lifespan=lifespan,
)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class ChatResponse(BaseModel):
    answer: str


@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": llm is not None}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    if llm is None:
        raise HTTPException(status_code=503, detail="모델이 준비되지 않았습니다.")

    with llm_lock:
        result = llm.create_chat_completion(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "당신은 한국어로 답변하는 에너지 분야 AI 전문가입니다. "
                        "가급적 한국어로 답하고 영어와 한자를 피하세요. "
                        "핵심 내용만 3~5문장으로 설명하세요. "
                        "확인되지 않은 사실은 추측하지 마세요."
                    ),
                },
                {"role": "user", "content": request.question},
            ],
            max_tokens=512,
            temperature=0.1,
        )

    answer = result["choices"][0]["message"]["content"] or ""
    return ChatResponse(answer=answer)
