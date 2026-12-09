# Step00 — Windows PowerShell 설치 및 실행

GitHub에서 받은 소스코드를 Windows PC에서 실행하는 절차입니다. 예시에서는 이미 동작하는 `D:\AI-Chatbot`에서 모델과 문서 데이터를 가져와 `D:\chat-bot-docker`를 실행합니다.

## 1. 소스코드 준비

Windows PowerShell, Git, Python 3.11을 사용하는 예시입니다. `D:\chat-bot-docker`를 이미 내려받았다면 `Set-Location` 명령부터 실행하세요.

```powershell
git clone https://github.com/Junhan-Ahn/chat-bot-docker.git 'D:\chat-bot-docker'
Set-Location 'D:\chat-bot-docker'
```

## 2. 모델과 문서 데이터 복사

이 프로젝트의 [.gitignore](../.gitignore)는 `models`, `data`, `.venv`를 Git에서 제외합니다. 사내 문서 원본과 검색 데이터는 접근 권한이 있는 원본 폴더에서 로컬로 복사합니다. 두 폴더를 합쳐 약 2.4 GiB의 여유 공간이 필요합니다.

```powershell
$source = 'D:\AI-Chatbot'
$target = 'D:\chat-bot-docker'

robocopy "$source\models" "$target\models" /E /R:2 /W:2
if ($LASTEXITCODE -ge 8) { throw '모델 복사 실패' }

robocopy "$source\data" "$target\data" /E /R:2 /W:2
if ($LASTEXITCODE -ge 8) { throw '문서 데이터 복사 실패' }
```

| 대상 경로 | 용도 |
| --- | --- |
| `models\Llama-3.2-3B-Instruct-Q4_K_M.gguf` | 답변 생성용 Llama 모델 |
| `models\ko-sroberta-multitask\` | 질문 임베딩에 쓰는 모델 폴더 전체 |
| `data\processed\chunks.json` | 키워드 검색과 출처 본문 조회에 쓰는 문서 조각 |
| `data\index\documents.faiss`, `data\index\metadata.json` | 의미 검색용 벡터 인덱스와 메타데이터 |
| `data\documents\`, `data\raw\` | 문서를 다시 처리할 때 쓰는 원본 데이터 |

`chunks.json`과 `data\index`는 같은 원본에서 복사하세요. 동작하는 데이터 세트를 통째로 가져왔으면 HWP 추출, 청크 분할, FAISS 인덱스 생성을 다시 할 필요가 없습니다. 문서가 바뀌면 [HWP 추출](../app/extract_hwp.py), [청크 분할](../app/chunk_documents.py), [FAISS 인덱스 생성](../app/build_embeddings.py) 순으로 실행해 검색 데이터를 갱신합니다. 이 버전의 추출·분할 스크립트에는 `D:\AI-Chatbot` 경로가 지정되어 있으므로 다른 작업 폴더에서 실행하기 전에 스크립트의 입력·출력 경로를 확인하세요.

## 3. Python 환경 준비

두 방법 중 하나를 사용하세요. 실행 명령의 `$chatbotPython`에는 선택한 환경의 Python 경로를 넣습니다.

### 방법 A. 같은 PC의 기존 환경 재사용

`D:\AI-Chatbot`이 이미 동작하는 PC에서는 아래 경로를 사용하면 패키지를 다시 설치할 필요가 없습니다. 작업 위치는 `D:\chat-bot-docker`로 지정합니다. 백엔드가 실행하는 소스와 읽는 데이터는 새 체크아웃에 있습니다.

```powershell
Set-Location 'D:\chat-bot-docker'
$chatbotPython = 'D:\AI-Chatbot\.venv\Scripts\python.exe'

& $chatbotPython -c "from llama_cpp import Llama; import fastapi, uvicorn, sentence_transformers, faiss; print('IMPORTS_OK')"
```

### 방법 B. 새 체크아웃의 독립 환경 사용

`.venv`가 없으면 새로 만듭니다. 이미 있는 환경에서는 먼저 import를 검사하고 빠진 패키지만 설치합니다. 이 저장소의 `requirements.txt`는 비어 있으므로 기본 API 패키지와 검색 패키지의 설치 명령을 각각 사용합니다.

```powershell
Set-Location 'D:\chat-bot-docker'
if (-not (Test-Path -LiteralPath '.\.venv\Scripts\python.exe')) {
    py -3.11 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python 가상환경 생성 실패' }
}
$chatbotPython = 'D:\chat-bot-docker\.venv\Scripts\python.exe'

& $chatbotPython -c "import fastapi, uvicorn"
if ($LASTEXITCODE -ne 0) {
    & $chatbotPython -m pip install fastapi 'uvicorn[standard]'
    if ($LASTEXITCODE -ne 0) { throw 'API 패키지 설치 실패' }
}

& $chatbotPython -c "import sentence_transformers, faiss"
if ($LASTEXITCODE -ne 0) {
    & $chatbotPython -m pip install -r .\requirements-step05.txt
    if ($LASTEXITCODE -ne 0) { throw '검색 패키지 설치 실패' }
}

& $chatbotPython -c "from llama_cpp import Llama; print('LLAMA_CPP_OK')"
```

`LLAMA_CPP_OK`가 표시되지 않으면 Visual Studio C++ Build Tools와 CMake가 설치된 PC에서 **x64 Developer PowerShell for Visual Studio**를 열어 CPU 버전을 빌드합니다. 이 창에서 `Get-Command cl, nmake, cmake`로 빌드 도구가 잡히는지 확인하세요.

```powershell
Set-Location 'D:\chat-bot-docker'
$chatbotPython = 'D:\chat-bot-docker\.venv\Scripts\python.exe'
$env:CMAKE_GENERATOR = 'NMake Makefiles'
$env:CMAKE_ARGS = '-DGGML_CUDA=OFF'
& $chatbotPython -m pip install --no-binary llama-cpp-python 'llama-cpp-python==0.3.16'
if ($LASTEXITCODE -ne 0) { throw 'Llama CPU 패키지 설치 실패' }
& $chatbotPython -c "from llama_cpp import Llama; print('LLAMA_CPP_OK')"
```

검색 패키지는 가상환경별로 설치합니다. `sentence-transformers`를 처음 설치할 때는 PyTorch와 Transformers 등의 의존성도 설치되므로 다운로드가 많을 수 있습니다.

### 검색 동작 확인

위에서 `$chatbotPython`을 설정한 창에서 실행합니다. 문서명과 조항이 표시되면 로컬 임베딩 모델과 FAISS 인덱스가 정상적으로 로드된 것입니다.

```powershell
& $chatbotPython -X utf8 -m app.hybrid_search '질병으로 장기간 출근할 수 없을 때'
```

## 4. 백엔드 실행 · PowerShell 창 1

아래 예시는 새 체크아웃의 가상환경을 사용합니다. 방법 A를 선택했다면 아래 `$chatbotPython` 값을 `D:\AI-Chatbot\.venv\Scripts\python.exe`로 지정하세요.

```powershell
Set-Location 'D:\chat-bot-docker'
$chatbotPython = 'D:\chat-bot-docker\.venv\Scripts\python.exe'
& $chatbotPython -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

`Application startup complete`가 표시되면 이 창을 켜 둡니다.

## 5. 프런트엔드 실행 · PowerShell 창 2

[frontend/server.py](../frontend/server.py)는 기본적으로 `127.0.0.1:8080`에서 수신합니다. 다른 주소나 포트가 필요한 경우 `CHATBOT_FRONTEND_HOST`와 `CHATBOT_FRONTEND_PORT`를 설정하세요.

**프런트엔드를 시작하기 전에 같은 PowerShell 창에서 `CHATBOT_BACKEND`를 설정합니다.** 방법 A를 선택했다면 이 창에서도 `$chatbotPython`에 기존 환경의 경로를 지정하세요.

```powershell
Set-Location 'D:\chat-bot-docker'
$chatbotPython = 'D:\chat-bot-docker\.venv\Scripts\python.exe'
$env:CHATBOT_FRONTEND_HOST = '127.0.0.1'
$env:CHATBOT_FRONTEND_PORT = '8080'
$env:CHATBOT_BACKEND = 'http://127.0.0.1:8000'
& $chatbotPython .\frontend\server.py
```

`CHATBOT_BACKEND`는 프런트엔드가 요청을 전달하는 FastAPI 주소입니다. 브라우저에는 프런트엔드가 실제로 수신하는 주소를 사용하세요.

## 6. 동작 확인 · PowerShell 창 3

아래는 프런트엔드를 `127.0.0.1:8080`에 바인딩한 예시입니다. 다른 IP에 바인딩했다면 `$frontendUrl` 값을 해당 주소로 바꾸세요.

```powershell
$frontendUrl = 'http://127.0.0.1:8080'
Invoke-RestMethod 'http://127.0.0.1:8000/health'
Invoke-RestMethod "$frontendUrl/api/health"
Start-Process $frontendUrl
```

두 상태 응답에서 `status`가 `ok`이고 `model_loaded`가 `True`이면 프런트엔드에서 백엔드의 Llama 모델 준비 상태를 확인한 것입니다. 브라우저에서 사내 규정에 관한 질문을 보내고, 답변과 출처가 표시되는지 확인하세요. 출처를 열어 해당 조항의 본문도 확인합니다.

| 증상 | 확인할 항목 |
| --- | --- |
| `ModuleNotFoundError` | 서버 창의 `$chatbotPython`이 패키지를 설치한 환경을 가리키는지 확인합니다. |
| 백엔드 시작 중 모델을 읽지 못함 | `models`의 GGUF 파일 이름과 경로를 확인합니다. |
| `/health`는 성공하지만 검색에서 오류가 남 | 임베딩 모델 폴더 전체, `chunks.json`, FAISS 파일 두 개를 확인합니다. 모델 시작 검사와 검색 데이터 로드는 서로 다른 단계입니다. |
| `WinError 10048` | 기존 서버가 `8000` 또는 `8080`을 사용 중인지 확인합니다. 기존 서버를 종료한 뒤 다시 실행합니다. |
| `WinError 10049` | `frontend/server.py`에 지정된 수신 IP가 현재 PC에 할당되어 있는지 확인합니다. |
| 프런트엔드 `/api/health`에서 `502` | 백엔드 `/health`를 먼저 확인하고, 프런트엔드를 시작한 창의 `CHATBOT_BACKEND`가 백엔드 주소와 일치하는지 확인합니다. |


## 2026-12-09 실행 기록

`D:\AI-Chatbot`의 작업 데이터로 `D:\chat-bot-docker`를 준비했습니다. 대상 가상환경에 검색 패키지를 설치하고 결합 검색을 실행해 결과를 확인했습니다. 설치 가이드 추가와 기존 단계 문서 정리는 GitHub 커밋에서 확인할 수 있습니다. [설치 가이드 추가](https://github.com/Junhan-Ahn/chat-bot-docker/commit/a6135368299bdd279c7d33f1339add58cd657101) · [이전 문서 정리](https://github.com/Junhan-Ahn/chat-bot-docker/commit/837de03fee9362c1f5164fbfd22a1748f4bb9115)

Windows에서 준비한 이미지로 Ubuntu에 배포하는 작업은 [Docker Step 01](Docker-Step01.md)부터 이어집니다.
