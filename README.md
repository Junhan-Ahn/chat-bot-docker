# Local Llama RAG Chatbot — 교육용 POC

Intel Core i5 (16GB RAM, CPU only)에서 시작해 NVIDIA L4 (24GB VRAM) 환경으로 확장하는 **완전 로컬 RAG 챗봇** 교육 프로젝트입니다.

## 개발 상태
- **Stage 01:** 환경 설정 및 로컬 연결 테스트용 코드 제공 (사용자 PC에서 실행 확인 필요)
- **Stage 02:** Llama 3.2 3B Q4 모델 다운로드 및 llama.cpp 실행 가이드 제공
- **Stage 03:** localhost의 OpenAI 호환 API 사용 예제 제공
- **Stage 04–12:** 순차 개발 예정. 아직 구현/테스트 완료 아님

> ⚠️ 이 저장소의 코드는 교육용 출발점입니다. 개인 PC에서의 실제 실행 테스트가 아직 이루어지지 않았습니다.

## 시작
1. Windows에서 Python 3.11, Git, VS Code 설치
2. `git clone https://github.com/Junhan-Ahn/chat-bot.git`
3. `cd chat-bot`
4. `py -3.11 -m venv .venv`
5. `.\.venv\Scripts\python.exe app\hello.py`
6. `docs/step02-local-llama.md`을 보고 모델 설치
7. `docs/step03-local-api.md`을 보고 Python API 호출

## 보안
모델 가중치, 사내문서, .env, 데이터베이스, 개인정보를 GitHub에 커밋하지 마세요. Private 저장소도 예외가 아닙니다.

## 아키텍처
```
브라우저 → Streamlit → FastAPI / RAG → FAISS 검색
                                 └─ localhost llama.cpp → 로컬 Llama GGUF
```

추후 L4 GPU에서는 같은 API 인터페이스를 사용해 llama.cpp CUDA 또는 vLLM으로 교체할 수 있습니다. 추론 엔진 교체 시 모델 호환성과 응답 품질을 다시 검증합니다.
