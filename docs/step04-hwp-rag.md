# Step 04 — HWP 5 문서 검색과 로컬 Llama RAG

## 범위와 검증 상태

Windows PowerShell 5.1, Python 3.11, CPU 전용 Llama 3.2 3B GGUF 환경에서 개발.

사용자 로컬 테스트 결과:
- HWP 5 OLE 파일 구조 확인: FileHeader/BodyText 존재, 섹션 1개
- 인사규정 추출·조항 분할: 총 75개 조항, '휴직' 포함 조항 14개
- 최초 RAG 호출: /chat에서 한국어 답변과 sources 반환
- 초기 검색은 제1·3·4조를 반환하는 정확도 문제 발견
- 키워드 검색 개선 후 사용자가 검색 성공을 확인

**주의:** GitHub에 올린 코드는 대화에서 재구성·정리한 버전입니다. GitHub 버전 전체를 사용자 PC에서 재실행한 것은 아니므로, 로컬 성공 기록과 새 코드의 검증을 구별합니다.

## 설치

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe -m pip install olefile
```

HWP 5 OLE 파일을 `data\raw\`에 보관합니다. `*.hwpx`는 이 로더의 대상이 아닙니다.

## 실행 순서

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe app\test_hwp.py "data\raw\sample.hwp"
.\.venv\Scripts\python.exe app\extract_hwp.py
.\.venv\Scripts\python.exe app\chunk_documents.py
.\.venv\Scripts\python.exe app\search_documents.py "휴직에 관한 규정"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

`sample.hwp`는 사용자의 실제 파일명으로 바꿉니다. 추출 결과는 `data\processed\*.hwp.json`, 청크는 `data\processed\chunks.json`에 저장됩니다.

## API

- `GET /health`: 모델 준비 상태
- `POST /chat`: JSON `{"question":"휴직에 관한 규정"}`
- 응답: `{"answer":"...", "sources":[{"id":1,"document":"...","article":"제46조","page":null}]}`

PowerShell 5.1 UTF-8 예제:

```powershell
$body = @{question="휴직에 관한 규정"} | ConvertTo-Json
$response = Invoke-WebRequest -Uri "http://127.0.0.1:8000/chat" -Method Post -ContentType "application/json; charset=utf-8" -Body ([System.Text.Encoding]::UTF8.GetBytes($body)) -UseBasicParsing
$json = [System.Text.Encoding]::UTF8.GetString($response.RawContentStream.ToArray())
$result = $json | ConvertFrom-Json
$result.answer
$result.sources | Format-Table
```

## 설계 한계와 개선 계획

1. HWP 제어문자·표·각주·서식은 텍스트 추출에서 손실될 수 있으며 페이지 번호는 제공하지 않습니다.
2. 정규식 기반 조항 분할은 목차·복합 조항·특이한 개정 문구에서 잘못 나뉠 수 있습니다.
3. 현재 검색은 키워드 부분문자열 빈도 기반으로 한국어 의미 검색이 아닙니다. 단어가 많이 반복되는 조항에 편향됩니다.
4. `sources`는 **모델에 전달한 검색 결과**이며, 답변의 사실 정확성을 검증한 인용이 아닙니다.
5. 인사·노무 판단에 사용하기 전에 HWP 원문과 해당 조항을 직접 대조해야 합니다.
6. 다음 Step 05에서 한국어 임베딩과 하이브리드 검색, 근거 검증을 추가합니다.

## 보안

`data/`, `models/`, `.env`는 .gitignore 대상입니다. 인사규정 원본, 추출 JSON, 직원 개인정보, 모델 가중치는 GitHub에 업로드하지 않습니다. 문서 내용은 로컬 PC에서만 처리합니다.
