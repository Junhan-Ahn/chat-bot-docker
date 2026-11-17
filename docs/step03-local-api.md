# Step 03 — FastAPI로 로컬 Llama 한국어 챗봇 API 구성

> 2026-11-17. **사용자 PC에서 확인된 결과:** `POST /chat` 호출 성공, 한국어 답변 생성 성공, Windows PowerShell 5.1 UTF-8 응답 디코딩 성공. **GitHub에 올라간 코드는 당시 안내한 코드에 프롬프트/토큰 설정을 개선한 재현용 예제**로, 이 최종 버전을 PC에서 다시 실행한 결과까지 확인된 것은 아닙니다.

## 목표

```text
PowerShell / Swagger UI
         |
         | HTTP POST /chat, JSON UTF-8
         v
FastAPI 127.0.0.1:8000
         |
         v
llama-cpp-python 0.3.16 (CPU)
         |
         v
Meta Llama 3.2 3B Instruct Q4_K_M (로컬 GGUF)
```

사내 문서 RAG는 아직 연결하지 않았습니다. 모델은 일반 지식 기반으로 답하므로 사내 업무 사실을 검증 없이 신뢰하면 안 됩니다.

## 1. 전제조건

- [Step 01](step01-environment.md): Windows/Python/GitHub
- [Step 02](step02-local-llama.md): Visual Studio C++ Build Tools, `llama-cpp-python==0.3.16` 빌드 및 설치
- 모델 파일: `D:\AI-Chatbot\models\Llama-3.2-3B-Instruct-Q4_K_M.gguf`
- Python 3.11 가상환경: `D:\AI-Chatbot\.venv`

## 2. FastAPI 설치

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe -m pip install fastapi "uvicorn[standard]"
.\.venv\Scripts\python.exe -c "import fastapi, uvicorn, llama_cpp; print('STEP03_READY')"
```

프로젝트의 `app/main.py`를 사용합니다. 서버 시작 시 모델을 한 번 로딩하고, `/chat` 요청은 lock으로 직렬화합니다. CPU PC에서 여러 요청을 동시에 빠르게 처리하도록 설계된 서버는 아닙니다.

## 3. 서버 시작

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

예상 로그:

```text
Llama 모델 로딩 중...
Llama 모델 로딩 완료
INFO: Application startup complete.
INFO: Uvicorn running on http://127.0.0.1:8000
```

- 헬스 체크: http://127.0.0.1:8000/health
- API 문서: http://127.0.0.1:8000/docs
- 질문 API: `POST http://127.0.0.1:8000/chat`

```json
{"question": "서울에너지공사의 열수요예측에 AI를 활용하는 방법은?"}
```

응답 형태:

```json
{"answer": "한국어 답변 ..."}
```

## 4. Windows PowerShell 5.1에서 한글 깨짐 문제

처음 `Invoke-RestMethod`로 질문했을 때 응답이 다음처럼 깨졌습니다.

```text
ìì¸ìëì§ê³µì¬ì...
```

이는 HTTP 응답 본문의 UTF-8 바이트가 PowerShell 5.1에서 잘못 디코딩된 현상으로 판단되었습니다. **서버는 실제 한국어 답변을 생성하고 있었습니다.** 아래처럼 응답 바이트를 직접 UTF-8로 변환하자 정상 출력됐습니다.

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

이 방법은 Windows PowerShell **5.1**에서 사용자 테스트로 정상 출력 확인됐습니다.

## 5. 모델 답변 품질 관찰 및 개선

성공한 응답에는 영어 `etc.`, `deep learning`, 한자 `精度`, `评価`, 중복 표현이 포함되었고 답변이 문장 중간에 끊겼습니다. **인코딩 오류와 모델 출력 품질 문제는 별개입니다.**

`app/main.py`의 예제에서는 다음을 조정했습니다.

- 시스템 프롬프트: 한국어 중심, 짧고 정확한 설명, 근거 없는 추측 억제
- `temperature=0.1`: 답변 변동성 감소
- `max_tokens=512`: 기존 256보다 길게 생성

주의: 프롬프트만으로 영어/한자 혼용이나 사실 오류가 완전히 해결되지는 않습니다. `n_ctx=2048`에서는 입력·출력 길이 합계에 주의해야 합니다. CPU 추론 시간도 증가할 수 있습니다.

## 6. 테스트 상태

| 항목 | 상태 |
|---|---|
| FastAPI 서버 실행 | 사용자 테스트 성공 |
| `POST /chat` | 사용자 테스트 성공 |
| 로컬 Llama 모델 한국어 생성 | 사용자 테스트 성공 |
| PowerShell 5.1 UTF-8 디코딩 | 사용자 테스트 성공 |
| 프롬프트 개선 버전 재테스트 | 아직 미확인 |
| 문서 검색(RAG) | 미구현, 다음 단계 |

## 7. 보안 및 운영 참고

- `--host 127.0.0.1`로 로컬 PC에서만 수신
- 사내 문서나 민감 정보를 공개 GitHub 저장소에 올리지 않음
- 인증·접근통제·로깅·요청 제한 없이 외부 네트워크에 API를 공개하지 않음
- 운영 서버에서 CPU 단일 인스턴스 구성은 다중 동시 사용자 요구에 적합하지 않음

다음 단계: Step 04 문서 로딩(PDF/DOCX/TXT) 및 텍스트 추출.
