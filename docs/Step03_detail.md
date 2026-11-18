
# Step03_detail — FastAPI 로컬 Llama 서버 구축, 한국어 API 테스트, UTF-8 오류 해결

> 완전 초보자용 재현 매뉴얼. 기존 [Step03 요약](step03-local-api.md) 수정 없음.  
> 환경: Windows PowerShell 5.1, Python 3.11, RAM 16GB, GPU 없음, 프로젝트 `D:\AI-Chatbot`.  
> 이번 단계의 성과: **포트 8000에서 FastAPI 서버 실행**, **POST /chat 한국어 답변 성공**, **PowerShell 5.1 응답 한글 깨짐 해결**.

## 1. 먼저 이해할 용어

- **FastAPI**: Python 프로그램을 웹 API 형태로 만드는 프레임워크.
- **Uvicorn**: FastAPI 프로그램을 실제로 실행하는 서버.
- **API**: 다른 앱이 요청을 보내면 응답을 돌려주는 통신 기능.
- **HTTP**: 웹 브라우저와 서버가 통신하는 규칙.
- **GET**: 상태 조회에 많이 쓰는 요청 방식.
- **POST**: 질문 같은 데이터를 서버로 전송할 때 사용.
- **JSON**: `{"question":"안녕하세요"}`처럼 데이터를 표현하는 방식.
- **URL**: 서버 주소.
- **127.0.0.1**: 지금 사용 중인 **내 PC**를 뜻한다.
- **8000**: Llama AI 백엔드 API가 사용하는 포트 번호.
- **8080**: 이후 별도로 만드는 브라우저 프런트엔드 포트 번호.
- **UTF-8**: 한글을 포함한 문자열 인코딩 방식.
- **Swagger UI**: FastAPI가 자동으로 제공하는 브라우저 API 테스트 화면(`/docs`).

프로그램 연결:

```text
브라우저 / Swagger / PowerShell
       ↓ HTTP POST /chat
127.0.0.1:8000 FastAPI
       ↓
llama-cpp-python
       ↓
Llama-3.2-3B-Instruct-Q4_K_M.gguf
       ↓
JSON answer (한국어 답변)
```

**Step 03 당시에는 사내 문서 검색이 없었다.** Step 04에서 HWP 검색 기능을 붙였다. 현재 GitHub의 `app/main.py`는 **Step 04까지 반영된 버전**이므로 당시의 Step 03과 응답 형식이 달라질 수 있다.

## 2. 사전 준비 확인

PowerShell을 열고:

```powershell
cd D:\AI-Chatbot

.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -c "from llama_cpp import Llama; print('LLAMA_OK')"
Get-Item .\models\Llama-3.2-3B-Instruct-Q4_K_M.gguf
```

Python 3.11, `LLAMA_OK`, 모델 파일 정보가 출력되어야 한다.

## 3. FastAPI 설치

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe -m pip install fastapi "uvicorn[standard]"
```

성공 확인:

```powershell
.\.venv\Scripts\python.exe -c "import fastapi, uvicorn, llama_cpp; print('STEP03_READY')"
```

`STEP03_READY`가 나타나면 필요한 Python 모듈을 import할 수 있다.

**requirements.txt**는 Python 패키지 목록을 기록한 파일이다. 현재 저장소에서는 Step 04까지 추가했으므로 초기 Step 03 당시와 내용이 다르다. 확인:

```powershell
Get-Content .\requirements.txt
```

Windows에서는 `llama-cpp-python`을 다시 설치하려 할 때 C++ 컴파일이 필요할 수 있다. Step 02의 성공 환경을 유지하는 것이 좋다.

## 4. app/main.py 파일 만들기 및 코드 이해

VS Code에서 프로젝트 `D:\AI-Chatbot`을 열고 `app` 폴더에 `main.py`가 있는지 확인한다.

**이미 Step 04까지 성공한 PC라면 이 파일을 덮어쓰지 않는다.** 학습을 위한 Step 03 최소 코드 예제는 다음과 같다. 실제 실행에는 **현재 프로젝트의 [app/main.py](../app/main.py)** 를 사용한다.

```python
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from llama_cpp import Llama

MODEL_PATH = Path(r"D:\AI-Chatbot\models\Llama-3.2-3B-Instruct-Q4_K_M.gguf")
llm = None
llm_lock = Lock()

@asynccontextmanager
async def lifespan(app: FastAPI):
    global llm
    llm = Llama(model_path=str(MODEL_PATH),
                n_ctx=2048, n_threads=8, n_gpu_layers=0, verbose=False)
    try:
        yield
    finally:
        llm = None

app = FastAPI(lifespan=lifespan)

class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)

@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": llm is not None}

@app.post("/chat")
def chat(request: ChatRequest):
    if llm is None:
        raise HTTPException(status_code=503, detail="모델이 준비되지 않았습니다.")
    with llm_lock:
        result = llm.create_chat_completion(
            messages=[
                {"role": "system", "content": "당신은 한국어로 답변하는 에너지 분야 전문가입니다."},
                {"role": "user", "content": request.question},
            ],
            max_tokens=512, temperature=0.1,
        )
    return {"answer": result["choices"][0]["message"]["content"] or ""}
```

- `MODEL_PATH`: GGUF 파일 위치.
- `lifespan`: 서버 시작 시 모델 한 번 로딩, 종료 시 해제.
- `Llama`: CPU 추론 엔진.
- `ChatRequest`: 질문이 최소 1자, 최대 2,000자인지 검사.
- `/health`: 모델 준비 상태.
- `/chat`: 질문을 전달하고 모델 응답 반환.
- `Lock`: 여러 요청이 하나의 모델을 동시에 사용하지 않도록 직렬화.
- `max_tokens=512`: 출력 토큰 상한.
- `temperature=0.1`: 다양성을 낮춰 응답 편차를 줄이지만 사실성을 보장하지는 않음.

처음 Step 03에서 사용하던 값은 `max_tokens=256`, `temperature=0.2`에 가까웠으며, 한국어 품질과 답변 잘림을 개선하려 `512`와 `0.1` 설정을 제안했다.

## 5. 서버 시작 — PowerShell 창 A

1. PowerShell 창을 하나 새로 연다.
2. 아래 두 줄을 입력한다.

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- `-m uvicorn`: Python 모듈 형태로 서버 시작.
- `app.main:app`: `app\main.py` 안의 `app` 객체.
- `--host 127.0.0.1`: 외부 네트워크가 아닌 내 PC에서만 연결.
- `--port 8000`: 포트 8000 사용.

예상 로그:

```text
Llama 모델 로딩 중...
Llama 모델 로딩 완료
INFO: Application startup complete.
INFO: Uvicorn running on http://127.0.0.1:8000
```

**현재 Step 04 버전**에서는 `Llama RAG 서버 준비 완료` 같은 메시지가 나온다. 서버가 정상으로 실행되면 PowerShell 입력 프롬프트로 돌아오지 않고 서버가 계속 대기한다. **이것이 정상**이다. 서버를 종료하려면 서버 창에서 **Ctrl+C**.

## 6. 두 번째 PowerShell 창 B 열기

서버 창 A는 종료하지 않는다. 시작 메뉴에서 PowerShell을 한 번 더 열어 **테스트용 창 B**로 사용한다. 서버가 켜진 상태에서 테스트한다.

## 7. /health 확인

브라우저 Chrome 또는 Edge 주소창에 다음 입력:

`http://127.0.0.1:8000/health`

예시:

```json
{"status": "ok", "model_loaded": true}
```

PowerShell에서도:

```powershell
Invoke-WebRequest -Uri "http://127.0.0.1:8000/health" -UseBasicParsing
```

HTTP `200 OK`이면 웹 API가 응답 중이다. 서버가 꺼져 있으면 연결 오류가 난다.

## 8. /docs Swagger 화면에서 질문 전송

1. 브라우저에서 `http://127.0.0.1:8000/docs` 접속.
2. **POST /chat** 영역을 찾아 클릭.
3. **Try it out**을 누른다.
4. 입력 JSON에 다음을 쓴다.

```json
{
  "question": "지역난방의 원리를 쉽게 설명해줘"
}
```

5. **Execute**를 누른다.
6. 아래 **Response body**에서 답변을 읽는다.

Step 03 응답은 보통 `{"answer": "..."}` 구조였고, Step 04의 RAG 버전은 `answer`뿐 아니라 검색된 문서 `sources`도 반환한다.

## 9. PowerShell 5.1에서 한글 깨짐 현상

당시 `Invoke-RestMethod` 사용 시 실제로 한국어 답변이 다음처럼 깨졌다.

```text
ìì¸ìëì§ê³µì¬ì...
```

서버가 한글을 못 만든 것이 아니라, PowerShell 5.1에서 응답 본문의 UTF-8 바이트를 다른 인코딩으로 해석한 문제로 판단되었다.

**실제 사용자 PC에서 성공한 UTF-8 수동 디코딩 방법**:

```powershell
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)

$body = @{
    question = "서울에너지공사의 열수요예측에 AI를 활용하는 방법은?"
} | ConvertTo-Json

$response = Invoke-WebRequest `
    -Uri "http://127.0.0.1:8000/chat" `
    -Method Post `
    -ContentType "application/json; charset=utf-8" `
    -Body ([System.Text.Encoding]::UTF8.GetBytes($body)) `
    -UseBasicParsing

$utf8 = [System.Text.Encoding]::UTF8
$json = $utf8.GetString($response.RawContentStream.ToArray())
$result = $json | ConvertFrom-Json

$result.answer
```

**하나씩 의미**:

1. `$body`: 질문을 JSON으로 구성.
2. `UTF8.GetBytes($body)`: 한글 질문을 UTF-8 바이트로 인코딩.
3. `Invoke-WebRequest`: FastAPI 서버에 POST 요청.
4. `RawContentStream.ToArray()`: 서버가 보낸 원본 응답 바이트를 가져옴.
5. `UTF8.GetString(...)`: UTF-8 문자열로 디코딩.
6. `ConvertFrom-Json`: JSON을 PowerShell 객체로 변환.
7. `$result.answer`: 생성 답변만 출력.

**중요**: PowerShell 줄 끝 역따옴표(`) 다음에는 **공백이 없어야** 명령을 다음 줄로 이어 쓴다. 구문이 헷갈리면 아래 Step 04에서 제공하는 한 줄 HTTP 요청을 이용할 수 있다.

## 10. 모델 응답 품질 문제 구별

한글이 정상 출력된 후에도 영어 `etc.`, `deep learning`이나 일부 한자 혼용, 중복 문장, 문장 잘림이 관찰되었다.

이는 네트워크/인코딩 문제와 별개의 **언어모델 생성 품질 문제**다.

| 항목 | 관찰 | 개선 방법 |
|---|---|---|
| 답변 중간 잘림 | 출력 토큰 한도 부족 가능 | `max_tokens` 256 → 512 |
| 영어·한자 혼용 | 모델 생성 특성 | 한국어 중심 시스템 프롬프트 |
| 중복 문장 | 모델 반복 출력 | 낮은 `temperature` 검토 |
| 사실과 다른 내용 | 모델 환각 | Step 04에서 원문 RAG 검색 추가 |

프롬프트와 설정을 바꿔도 **오답이 완전히 없어지는 것은 아니다**.

## 11. 오류 확인과 고치기

**서버 연결 거부**: 창 A가 켜져 있는지 먼저 확인.

```powershell
Test-NetConnection -ComputerName 127.0.0.1 -Port 8000
```

**포트 8000 이미 사용 중**: 같은 포트로 서버를 두 개 실행했을 수 있다.

```powershell
Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
```

무작정 다른 프로세스를 종료하지 말고 현재 실행 중인 서버 PowerShell 창을 확인한다.

**Error loading ASGI app**: 프로젝트 위치와 소스 확인:

```powershell
cd D:\AI-Chatbot
Test-Path .\app\main.py
.\.venv\Scripts\python.exe -c "import app.main; print('IMPORT_OK')"
```

**ModuleNotFoundError**:

```powershell
.\.venv\Scripts\python.exe -m pip show fastapi
.\.venv\Scripts\python.exe -m pip show uvicorn
.\.venv\Scripts\python.exe -m pip show llama-cpp-python
```

**CPU 응답이 느린 경우**: 3B 모델의 로컬 CPU 추론은 시간이 걸린다. 서버에서 `Lock`을 사용하므로 동시 요청은 줄을 선다. 이 구성은 40명 동시 사용을 위한 성능/인증/보안을 보장하지 않는다.

## 12. 마무리 테스트

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

서버 창을 켜 둔 채 새 창/브라우저에서 `/health`, `/docs`, POST `/chat`를 확인. 한국어 질문이 깨지지 않고 답변되면 Step 03 완료.

**사용자 실제 결과**: FastAPI 실행, `POST /chat`, PowerShell UTF-8 한국어 출력 모두 성공. GitHub의 이후 코드 개선 버전 전체를 다시 테스트했다는 뜻은 아니다.

**다음 문서**: [Step04_detail.md](Step04_detail.md).
