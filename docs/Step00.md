# Step00 — 사내 문서 검색 챗봇 소프트웨어 구성도

**범위** Step01~Step07 구현 및 실습 환경 · **기준일** 2026년 12월 2일 · **작업 폴더** D:\AI-Chatbot

이 챗봇은 브라우저 화면, Python 프런트엔드 서버, FastAPI 백엔드, 사내 문서 검색 모듈, 로컬 Llama로 구성된다. HWP에서 추출한 조항은 먼저 검색용 데이터로 만든다. 챗봇은 질문이 들어오면 그 데이터를 검색하고, 필요한 경우에만 Llama로 답변을 생성한다.

## 1. 실행 구성도 — 질문부터 답변·출처까지

```mermaid
flowchart TB
    subgraph UI["사용자 브라우저"]
        Home["index.html · styles.css<br/>채팅 화면과 추천 버튼"]
        Chat["app.js<br/>질문 전송 · 답변 · 출처 링크"]
        History["localStorage<br/>브라우저 대화 기록"]
        Viewer["document.html<br/>문서 본문과 선택 조항 표시"]
        Local["민원 대응 버튼<br/>학습 데이터가 없습니다"]
        Home --> Chat
        Home --> Local
        Chat <--> History
        Chat -->|"출처 링크"| Viewer
    end

    subgraph Web["프런트엔드 · TCP 8080"]
        Proxy["frontend/server.py<br/>정적 파일 제공 · API 프록시"]
    end

    subgraph API["백엔드 · 127.0.0.1:8000"]
        Main["app/main.py<br/>FastAPI · Pydantic · Uvicorn"]
        Topic["app/topic_search.py<br/>등록 주제어 · 문서명 + 조항 제목"]
        Hybrid["app/hybrid_search.py<br/>중복 제거 · 유사도 필터 · 순위 결합"]
        Keyword["app/search_documents.py<br/>키워드 · 조항 번호"]
        Semantic["app/semantic_search.py<br/>질문 임베딩 · FAISS"]
        Reply["응답 선택<br/>주제어 목록 또는 본문 · 근거 부족 안내 · Llama 생성"]
        Llama["llama-cpp-python · llama.cpp CPU<br/>Meta Llama 3.2 3B Instruct GGUF"]
        Main -->|"등록 주제어"| Topic
        Main -->|"그 외 질문"| Hybrid
        Hybrid --> Keyword
        Hybrid --> Semantic
        Topic --> Reply
        Hybrid --> Reply
        Reply -->|"관련 조항 2~3개"| Llama
        Llama -->|"생성 답변"| Reply
        Reply -->|"answer + sources"| Main
    end

    Chunks[("data/processed/chunks.json<br/>문서명 · 조항 · 본문")]
    Index[("data/index/<br/>documents.faiss · metadata.json")]
    Embed["로컬 한국어 임베딩 모델<br/>ko-sroberta-multitask"]

    Chat <-->|"/api/chat · /api/health"| Proxy
    Viewer <-->|"/api/document"| Proxy
    Proxy <-->|"/chat · /health · /document"| Main
    Topic --> Chunks
    Keyword --> Chunks
    Main -->|"/document에서 문서명으로 조회"| Chunks
    Semantic --> Index
    Semantic --> Embed
```

1. **브라우저와 프런트엔드.** Chrome이 HTML·CSS·JavaScript를 받는다. 질문을 보내면 JavaScript가 같은 사이트의 /api/chat을 호출하고, 프런트엔드 서버가 FastAPI /chat으로 전달한다. 민원 대응 버튼은 브라우저에서 안내를 바로 표시하며, 이 클릭으로 채팅 API 요청을 보내지 않는다.
2. **주제어 검색.** 등록된 단독 주제어와 일부 버튼 질문은 문서명과 조항 제목을 맞춰 관련 조항 목록, 조항 본문 또는 휴직 사유를 보여준다. 이 응답은 해당 조항을 직접 읽어 구성한다.
3. **결합 검색.** 그 외 질문은 키워드 검색과 의미 검색을 사용한다. 현재는 의미 유사도 0.45 이상인 후보를 대상으로 키워드 순위 가점과 중복 제거를 적용한다. 후보가 없으면 안내를, 한 조각이면 저장된 본문을, 두세 조각이면 해당 근거를 Llama에 전달해 작성한 답변을 반환한다.
4. **문서 보기.** 답변의 출처 링크를 누르면 document.html에서 해당 문서의 추출 본문을 열고 조항으로 이동한다. 문서 조회는 FAISS 검색을 다시 수행하지 않고 chunks.json에서 파일명을 찾는다. HWP 원본의 페이지 서식은 뷰어가 재현하지 않는다.

## 2. 데이터 구성도 — 사내 HWP에서 검색 인덱스까지

```mermaid
flowchart LR
    Raw[("data/raw 또는 data/documents<br/>HWP 5 원본")]
    Inspect["app/test_hwp.py<br/>OLE 및 HWP 내부 구조 점검"]
    Extract["app/extract_hwp.py<br/>olefile · struct · zlib"]
    Text[("data/processed<br/>문서별 HWP JSON")]
    Split["app/chunk_documents.py<br/>조항 번호 기준 분할"]
    Chunks[("data/processed/chunks.json")]
    Build["app/build_embeddings.py<br/>Sentence Transformers · NumPy · FAISS CPU"]
    Model["models/ko-sroberta-multitask<br/>한국어 모델 · 768차원"]
    Index[("data/index/documents.faiss<br/>정규화된 벡터")]
    Meta[("data/index/metadata.json<br/>벡터와 같은 순서의 조각 정보")]
    Keyword["search_documents.py · topic_search.py<br/>키워드와 등록 주제 조회"]
    Search["semantic_search.py<br/>질문 벡터와 유사한 조각 조회"]

    Raw -.-> Inspect
    Raw --> Extract --> Text --> Split --> Chunks
    Chunks --> Keyword
    Chunks --> Build
    Model --> Build
    Build --> Index
    Build --> Meta
    Index --> Search
    Meta --> Search
    Model --> Search
```

Step04의 일괄 실습은 data/raw를 사용하도록 경로를 지정한다. extract_hwp.py를 단독 실행할 때의 코드 기본 입력은 data/documents다. HWP 5 문서에서 텍스트를 추출하고, 조항 번호가 없는 문서는 본문 전체가 하나의 조각으로 남을 수 있다. HWPX·PDF·XLSX는 당시 배치에서 제외 대상으로 집계했다. 자세한 경로와 일괄 실행 절차는 [Step04 상세 문서](Step04_detail.md)에 있다.

실습에서는 **HWP 119개 → 검색 조각 3,655개 → 768차원 벡터 3,655개**를 만들었다. 문서 변경으로 chunks.json을 갱신하면 FAISS 인덱스와 메타데이터를 같은 실행에서 다시 만든 뒤 백엔드를 재시작한다. Llama와 임베딩 모델의 가중치는 이 과정에서 변경하지 않는다.

## 3. Step01~Step07 도입 순서

| 단계 | 사용한 도구·모듈 | 결과 |
|---|---|---|
| [Step01](Step01_detail.md) | Windows, PowerShell, winget, Python 3.11, venv, pip, VS Code, Git, GitHub | 개발환경 구축 및 가상환경·버전 관리 확인 |
| [Step02](Step02_detail.md) | Meta Llama 3.2 3B Instruct GGUF, llama.cpp, llama-cpp-python, Visual Studio 2022 C++ Build Tools, MSVC cl·nmake, CMake | Windows CPU에서 한국어 추론 검증. llama-cli.exe는 초기 실험에 사용했고, 서비스는 Python 바인딩을 사용한다. |
| [Step03](Step03_detail.md) | Uvicorn, FastAPI, Pydantic, llama-cpp-python, Swagger UI | 모델 로딩, /health 및 /chat API 구축 |
| [Step04](Step04_detail.md) | olefile, Python struct·zlib·json·re·pathlib, HTML·CSS·JavaScript, Python http.server·urllib | HWP 추출, 조항 분할, 키워드 RAG, 브라우저 화면과 프록시. 이후 출처 문서 보기를 추가했다. |
| [Step05](step05_detail.md) | Sentence Transformers, Transformers, PyTorch, Hugging Face Hub, NumPy, FAISS CPU | 한국어 임베딩 인덱스 구축과 CLI 의미 검색 검증 |
| [Step06](step06_detail.md) | 기존 키워드·의미 검색, 역순위 결합(RRF), 유사도 필터 | 결합 검색을 /chat에 연결하고 근거 부족 안내 및 단일 조항 본문 표시 적용 |
| [Step07](step07_detail.md) | 기존 데이터와 API, 명시적 주제어 규칙, 프런트엔드 버튼 | 문서명·조항 제목 검색, 휴직 사유, 휴가 조항 본문 표시, 사내제도·복리후생·민원 대응 버튼 |

## 4. 프로젝트에서 만든 소스 파일과 사용 위치

### 백엔드, 배치, 검증 스크립트

| 파일 | 도입 단계 | 어떻게 사용되는가 |
|---|---|---|
| [app/hellow.py](../app/hellow.py) | Step01 | Python·OS·CPU 정보를 출력하는 초기 환경 실습 스크립트 |
| [app/test_llama.py](../app/test_llama.py) | Step02 | Llama GGUF를 직접 로드해 한국어 추론을 확인하는 CLI |
| [app/main.py](../app/main.py) | Step03 이후 | 실제 FastAPI 진입점. 모델 수명 관리, /health, /chat, /document, 답변·출처 반환을 담당한다. |
| [app/main_step03_backup.py](../app/main_step03_backup.py) | Step03 기록 | 당시 FastAPI 코드 백업. 현재 실행 명령은 app.main:app을 사용한다. |
| [app/test_hwp.py](../app/test_hwp.py) | Step04 | 대표 HWP의 OLE 구조와 내부 스트림 검사 |
| [app/extract_hwp.py](../app/extract_hwp.py) | Step04 | HWP 5의 FileHeader와 BodyText를 읽고 문서별 텍스트 JSON 생성 |
| [app/chunk_documents.py](../app/chunk_documents.py) | Step04 | 텍스트를 조항별로 분할해 검색용 chunks.json 생성 |
| [app/search_documents.py](../app/search_documents.py) | Step04 | 질문 토큰, 문서 본문, 조항 번호로 키워드 후보 검색. CLI와 결합 검색에서 사용한다. |
| [app/build_embeddings.py](../app/build_embeddings.py) | Step05 | 한국어 모델로 조각을 임베딩하고 FAISS 인덱스와 메타데이터 저장 |
| [app/semantic_search.py](../app/semantic_search.py) | Step05 | 로컬 모델·인덱스 로딩, 질문 임베딩, FAISS 상위 후보 조회 |
| [app/hybrid_search.py](../app/hybrid_search.py) | Step06 | 두 검색을 결합하고 관련성이 낮은 후보와 중복을 제거한다. 짧은 질의의 일부 표현도 보완한다. |
| [app/topic_search.py](../app/topic_search.py) | Step07 | 등록 주제어와 추천 버튼 질문을 문서명 및 조항 제목에 연결하고, 휴직 사유를 원문에서 읽는다. |

### 프런트엔드

| 파일 | 어떻게 사용되는가 |
|---|---|
| [frontend/server.py](../frontend/server.py) | 8080번 포트에서 정적 화면을 제공하고 /api/chat·/api/health·/api/document를 백엔드로 전달한다. |
| [frontend/index.html](../frontend/index.html) | 채팅 화면, 추천 버튼, 입력창을 구성한다. 버튼별 질문과 민원 대응의 화면 안내를 정의한다. |
| [frontend/app.js](../frontend/app.js) | 버튼과 입력창 이벤트, API 호출, 대화 기록, 답변과 출처 링크 렌더링을 담당한다. |
| [frontend/styles.css](../frontend/styles.css) | 채팅 화면의 배치와 반응형 스타일, 출처와 문서 뷰어 스타일을 정의한다. |
| [frontend/document.html](../frontend/document.html) | 출처 문서를 읽어 렌더링하고 연결된 조항으로 이동한다. |
| [frontend/assets/seoul-energy-logo.png](../frontend/assets/seoul-energy-logo.png) | 브라우저에서 표시하는 로고 이미지다. |

frontend/seoul-energy-chatbot-frontend.zip과 frontend/seoul-energy-chatbot___/ 아래에 프런트엔드 배포본 및 복사본이 있다. 현재 실행 순서는 맨 위 frontend/server.py와 그 옆의 소스 파일을 기준으로 한다. tools/llama.cpp 및 tools/llama.cpp-b12455-backup에는 외부 추론 도구와 이전 배포본이 있다.

## 5. 운영에 필요한 구성과 확인 지점

| 구분 | 구성 및 확인 방법 |
|---|---|
| 실행 환경 | Windows의 Python 3.11 가상환경 .venv. Step05 실습에서 Python 3.11.9 사용 확인. |
| API·LLM | FastAPI, Uvicorn, Pydantic, llama-cpp-python 0.3.16, models/Llama-3.2-3B-Instruct-Q4_K_M.gguf |
| 문서 추출 | olefile과 Python 표준 라이브러리로 HWP 5를 처리한다. |
| 의미 검색 | Sentence Transformers 5.7.0, FAISS CPU 1.16.0, NumPy 2.4.6을 실습에서 확인했다. Transformers·PyTorch·Hugging Face Hub는 모델 로드와 임베딩에 사용된다. |
| 설치 목록 | [requirements-step05.txt](../requirements-step05.txt)는 의미 검색용 의존성을 선언한다. 확인한 requirements.txt는 비어 있으므로 Step02~Step04 환경 구축은 각 단계 문서의 설치 명령을 따른다. |
| 로컬 데이터 | models/의 GGUF와 임베딩 모델, data/의 원본·조각·인덱스·메타데이터가 실행에 필요하다. 사내 문서와 생성 데이터의 실제 내용은 이 구성도에 포함하지 않는다. |

**PowerShell 창 A**에서 백엔드를 시작한다.

```powershell
Set-Location D:\AI-Chatbot
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**PowerShell 창 B**에서 프런트엔드를 시작한다.

```powershell
Set-Location D:\AI-Chatbot
$env:CHATBOT_BACKEND = 'http://127.0.0.1:8000'
.\.venv\Scripts\python.exe .\frontend\server.py
```

브라우저는 frontend/server.py에 설정된 수신 주소의 8080번 포트로 접속한다. 백엔드가 준비됐는지 확인할 때는 8000번 포트의 /health를 사용한다. 프런트엔드의 /api/health도 같은 상태를 전달한다. Step08의 현행 규정 관리와 답변 품질 검증은 후속 범위다.
