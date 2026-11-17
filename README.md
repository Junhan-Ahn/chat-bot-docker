# Local Llama RAG Chatbot — 교육용 POC

Windows CPU PC에서 로컬 Llama 모델을 실행하고, 이후 사내 문서 검색(RAG)과 챗봇 UI를 구축하는 단계별 학습 프로젝트입니다.

## 개발 환경

- Windows / PowerShell, Intel Core i5-14400, 16GB RAM, GPU 없음
- Python 3.11 가상환경: `D:\AI-Chatbot\.venv`
- 로컬 모델: Meta Llama 3.2 3B Instruct Q4_K_M (GGUF)
- 모델 파일: `D:\AI-Chatbot\models\Llama-3.2-3B-Instruct-Q4_K_M.gguf` (GitHub에 보관하지 않음)
- 추론 라이브러리: `llama-cpp-python==0.3.16` (Visual Studio C++ Build Tools로 직접 컴파일)

## 진행 상태 (2026-11-17)

| 단계 | 진행 상태 |
|---|---|
| Step 01 — Windows/Python/GitHub 환경 | 사용자 완료 보고, 문서화 완료 |
| Step 02 — Llama 모델 실행 환경 | **C++ 빌드 및 llama-cpp-python 설치 성공**. 모델 응답 테스트는 아직 확인 전 |
| Step 03 — 로컬 API | **FastAPI /chat 및 PowerShell 5.1 UTF-8 한국어 응답 테스트 성공**, 코드·문서 기록 완료 |
| Step 04 — HWP 추출, 조항 분할, 키워드 검색, Llama RAG | **로컬 사용자 테스트 성공** (GitHub 정리 버전 재검증 필요) |\n| Step 05~12 — 임베딩, FAISS, UI, 평가, GPU 배포, 강의자료 | 예정 |

## 설치 및 문제 해결 가이드

1. [Step 01 — 개발환경·가상환경·GitHub](docs/step01-environment.md)
2. [Step 02 — GGUF 모델·llama.cpp 충돌·Visual Studio C++ Build Tools 설치](docs/step02-local-llama.md)
3. [Step 03 — FastAPI 로컬 API·PowerShell 5.1 UTF-8 해결](docs/step03-local-api.md)\n4. [Step 04 — HWP 문서 추출·조항 검색·RAG 연동](docs/step04-hwp-rag.md)

Step 02에서는 `llama-cli.exe --version` 실행 시 `0xC0000005` / `MSVCP140.dll` 충돌을 기록하고, Windows C++ Build Tools 설치 후 `llama-cpp-python==0.3.16`을 성공적으로 컴파일·설치한 과정을 정리했습니다.

## 지금 실행할 검증 명령

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe -c "from llama_cpp import Llama; print('LLAMA_CPP_OK')"
.\.venv\Scripts\python.exe .\app\test_llama.py
```

`app/test_llama.py`는 로컬 GGUF를 CPU로 불러와 지역난방 관련 한국어 질문에 답변하는 최소 실행 예제입니다. GitHub에 코드가 있어도 로컬 PC에는 별도로 `git pull` 등으로 동기화해야 합니다.

## 현재 Step 04 실행\n\n\`\`\`powershell\ncd D:\\AI-Chatbot\n.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt\n.\\.venv\\Scripts\\python.exe app\\extract_hwp.py\n.\\.venv\\Scripts\\python.exe app\\chunk_documents.py\n.\\.venv\\Scripts\\python.exe app\\search_documents.py "휴직에 관한 규정"\n.\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000\n\`\`\`\n\n회사 문서 파일은 로컬 `data/raw/`에만 저장합니다. 자세한 내용은 Step 04 문서를 참고하세요.\n\n## 예정 아키텍처

```text
웹 UI → FastAPI / RAG → 로컬 벡터 검색(FAISS)
                   └→ 로컬 GGUF Llama 추론(llama-cpp-python)
```

향후 NVIDIA L4 GPU 환경으로 확장할 때 CPU 빌드에서 GPU 호환 추론 엔진으로 전환하고 성능 및 라이선스를 다시 검토합니다.

## 데이터 및 라이선스 보안

사내 문서, 자격증명, 개인정보, 모델 파일(`*.gguf`), 가상환경(`.venv`)과 로컬 빌드 도구는 Git에 커밋하지 않습니다. Private 저장소도 예외가 아닙니다. Llama 사용 시 Meta Llama Community License를 확인합니다.

## Step 03 실행

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe -m pip install fastapi "uvicorn[standard]"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

API 테스트는 [Step 03 문서](docs/step03-local-api.md)를 참고하세요. 이 저장소의 Step 03 예제는 개선된 프롬프트를 사용하며, 개선 버전의 재실행 결과는 아직 확인되지 않았습니다.
