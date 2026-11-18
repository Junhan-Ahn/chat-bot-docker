
# Step04_detail — 구형 HWP 문서 추출·조항 분할·키워드 검색·Llama RAG 전체 실습

> 컴퓨터 초보자용 상세 매뉴얼 / Windows PowerShell 5.1, Python 3.11, 16GB RAM, GPU 없음. 기존 [Step04 요약](step04-hwp-rag.md) **변경 없음**.  
> **검증된 사용자 결과**: HWP OLE 구조 정상, 총 조항 75개, `휴직` 포함 조항 14개, 키워드 검색 수정 성공, FastAPI의 `answer`와 `sources` 응답 성공.
>
> **중요**: 사내 인사규정 원본·추출 JSON·직원 정보는 GitHub에 올리지 않는다.

## 1. Step04 목표: RAG란?

**RAG = Retrieval-Augmented Generation(검색 증강 생성)**.

Step 03에서는 사용자 질문을 Llama에 바로 전달했다. Step 04에서는 먼저 사내 규정에서 관련 조항을 찾고, 찾아낸 문서 내용을 Llama에 입력하여 답변한다. 모델을 다시 학습시킬 필요는 없다.

```text
사내 HWP 원본 (.hwp)
  ↓ HWP 텍스트 추출
data/processed/*.hwp.json
  ↓ 제1조·제2조·제3조 등 조항별 분리
data/processed/chunks.json
  ↓ 질문과 관련된 조항 키워드 검색
관련 조항 최대 3개
  ↓ 질문 + 해당 조항을 Llama에 제공
Llama 3.2 CPU 추론
  ↓
한국어 답변(answer) + 참조 자료(sources)
```

용어:
- **HWP5 OLE**: 예전 한글(HWP) 파일이 사용하는 복합 문서 구조.
- **HWPX**: XML 기반의 다른 파일 형식. 이번 코드에서는 지원하지 않는다.
- **olefile**: Python에서 OLE 구조 내부 데이터를 읽는 라이브러리.
- **FileHeader / BodyText / Section**: HWP 문서의 헤더/본문/본문 섹션 구조.
- **JSON**: 텍스트 데이터를 키와 값으로 저장하는 형식.
- **Chunking(청킹)**: 긴 문서를 제1조·제2조 등 검색하기 좋은 단위로 나누는 작업.
- **정규식**: `제46조` 같은 글자 패턴을 찾는 방법.
- **검색 점수**: 질문 단어와 본문 단어의 일치 횟수로 관련성을 수치화한 값.
- **Prompt**: Llama에 제공하는 지침·문서·질문 내용.
- **sources**: 모델에 제공한 검색된 자료 목록. **문장별 사실 검증 결과는 아님**.

## 2. 처음에는 PDF/DOCX/TXT를 검토했지만 HWP로 변경

초기 설계에서는 PDF, DOCX, TXT 파일을 읽는 일반 문서 로더를 고려했다. 사용자가 사내 문서는 **구형 HWP 중심**이라고 알려주어 그 환경에 맞게 `olefile` 기반 HWP5 텍스트 추출기로 변경했다.

**문서 확장자를 꼭 확인**해야 한다. `.hwp`와 `.hwpx`는 이름만 비슷할 뿐 파일 구조가 다르다. 구형 `.hwp`라 해도 일부 암호화/보호 문서는 처리되지 않을 수 있다.

## 3. 사내 문서를 보관할 로컬 폴더 준비

PowerShell에서:

```powershell
cd D:\AI-Chatbot

New-Item -ItemType Directory -Force .\data\raw
New-Item -ItemType Directory -Force .\data\processed
```

**Windows 탐색기에서 HWP 복사하는 방법**:

1. `Win+E`로 파일 탐색기 연다.
2. 주소창에 `D:\AI-Chatbot\data\raw` 입력 후 Enter.
3. 테스트 문서 `인사규정(개정 2026. 6. 9.).hwp`를 이 폴더에 복사한다.
4. 확장자가 `.hwp`인지 확인.
5. 파일 탐색기의 주소와 파일명이 정확히 맞는지 확인한다.

PowerShell에서 파일 목록 확인:

```powershell
Get-ChildItem .\data\raw -Filter *.hwp
```

이 파일명은 이전 실습에서 사용한 **실제 문서명**이다. 다른 HWP를 사용하는 경우 이후 명령에서 파일명을 바꾼다.

## 4. olefile 설치

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe -m pip install olefile
.\.venv\Scripts\python.exe -c "import olefile; print('OLEFILE_OK')"
```

`OLEFILE_OK`가 보이면 성공.

`pip install olefile`만 입력하면 다른 Python 환경에 설치할 수 있으므로 반드시 프로젝트 가상환경의 `python.exe -m pip`를 사용한다.

## 5. 첫 번째 프로그램: HWP OLE 구조 검사

**현재 GitHub 소스**: [app/test_hwp.py](../app/test_hwp.py).

VS Code에서 파일을 열어 보거나, 이미 해당 소스가 로컬에 있으면 바로 실행한다.

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe app\test_hwp.py ".\data\raw\인사규정(개정 2026. 6. 9.).hwp"
```

**왜 따옴표가 필요한가?** 파일명 안에 띄어쓰기, 괄호가 있어 PowerShell이 경로를 나누지 않도록 `"..." `로 묶는다.

이 프로그램은 다음을 확인한다:
- 파일이 OLE 문서인지: `olefile.isOleFile(...)`
- `FileHeader` 스트림 존재 여부
- `BodyText` 스트림 존재 여부
- `BodyText/Section...` 개수

**당시 사용자 실제 검사 결과**:

```text
파일: 인사규정(개정 2026. 6. 9.).hwp
OLE 파일 확인 성공
FileHeader: True
BodyText: True
섹션 수: 1
```

현재 GitHub 정리 버전에서는 `OLE 파일: True`처럼 출력 문구가 약간 다를 수 있다. **정상 판정은 OLE·FileHeader·BodyText가 True인지 확인하는 것**이다. 섹션 1개는 **문서 조항 1개**를 뜻하지 않는다.

**주의**: 과거에는 `python app\test_hwp.py`처럼 인수 없이 실행된 기록도 있었지만, 현재 GitHub 코드에서는 **HWP 파일 경로 인수를 반드시 전달**해야 한다.

## 6. 두 번째 프로그램: HWP 내부 텍스트 추출

**현재 코드**: [app/extract_hwp.py](../app/extract_hwp.py).

프로그램 내부 단계:
1. `FileHeader`의 플래그로 압축 여부 판단.
2. `BodyText/Section0` 등 섹션을 순서대로 읽음.
3. 압축된 섹션은 `zlib.decompress(raw,-15)`로 풀기.
4. HWP 레코드 헤더를 순서대로 해석.
5. 본문 텍스트 레코드 `HWPTAG_PARA_TEXT=67`만 추출.
6. UTF-16LE 문자 코드와 일부 HWP 제어문자 처리.
7. 원본 파일명과 텍스트를 JSON 파일에 저장.

**실행**:

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe app\extract_hwp.py
```

인수가 없으면 `data\raw` 폴더의 모든 `*.hwp` 파일을 처리한다. 파일 하나를 지정할 수도 있다.

```powershell
.\.venv\Scripts\python.exe app\extract_hwp.py ".\data\raw\인사규정(개정 2026. 6. 9.).hwp"
```

출력 경로 예시:

`D:\AI-Chatbot\data\processed\인사규정(개정 2026. 6. 9.).hwp.json`

결과 JSON의 구조(가상의 예시):

```json
{
  "source": "예시규정.hwp",
  "page": null,
  "text": "제1조(목적) ...\n제2조(적용범위) ..."
}
```

- `source`: 원본 문서명
- `text`: 추출된 텍스트
- `page`: 페이지. 이 간단 추출기에서는 정확한 페이지 경계를 얻을 수 없으므로 `null`.

### 6-1. JSON 파일이 생겼는지 확인

```powershell
Get-ChildItem .\data\processed -Filter *.hwp.json
```

첫 번째 추출된 파일의 데이터 검사:

```powershell
.\.venv\Scripts\python.exe -c "import json,pathlib; p=next(pathlib.Path('data/processed').glob('*.hwp.json')); d=json.loads(p.read_text(encoding='utf-8')); print('파일:',d['source']); print('전체 글자 수:',len(d['text'])); print(d['text'][:200])"
```

**품질 확인**: 실제 HWP 원본에서 알고 있는 조항 제목과 추출 텍스트를 비교한다. HWP의 표·각주·서식·제어문자·개정 표시 등은 누락/변형될 수 있다. 이 구현은 **모든 HWP 문서를 완벽하게 지원하지 않는다**.

## 7. 세 번째 프로그램: 조항별 분할

**현재 코드**: [app/chunk_documents.py](../app/chunk_documents.py).

긴 문서를 통째로 검색하는 대신 `제1조`, `제2조`, `제12조의2` 같은 조항 기준으로 나눈다.

정규식:

```python
ARTICLE = re.compile(
    r"(?m)^[ \t]*(제\s*\d+\s*조(?:의\s*\d+)?)(?=\s|[(（]|$)"
)
```

정규식이 **줄의 시작**에서 조항 표기를 찾으므로, 원문의 조항 제목이 줄 가운데 나타나거나 목차와 본문에 중복 등장하면 오류 가능성이 있다.

실행:

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe app\chunk_documents.py
```

결과는 `D:\AI-Chatbot\data\processed\chunks.json`에 저장된다.

청크 예시:

```json
{
  "id": "예시규정.hwp:1",
  "source": "예시규정.hwp",
  "article": "제1조",
  "page": null,
  "text": "제1조(목적) ..."
}
```

### 7-1. 실제 확인했던 전체 조항 수

```powershell
.\.venv\Scripts\python.exe -c "import json,pathlib; p=pathlib.Path('data/processed/chunks.json'); d=json.loads(p.read_text(encoding='utf-8')); print('전체 조항 수:',len(d)); print('첫 조항:',d[0]['article'] if d else '없음')"
```

**사용자 테스트 결과는 75개 조항**. 문서를 바꾸면 수치도 달라진다.

## 8. 네 번째 프로그램: 키워드 검색

**현재 코드**: [app/search_documents.py](../app/search_documents.py).

원리:
- `re.findall`으로 질문을 단어로 분리.
- `휴직에` → `휴직` 같이 조사를 일부 제거.
- `규정`, `내용`, `관한`, `알려줘` 등을 제외.
- 질문 핵심 단어가 조항 본문에서 나타나는 횟수에 점수를 준다.
- 조항 시작 부분에 나타나면 점수 가중.
- `제46조`와 같이 조항 번호를 직접 질문하면 추가 가중.
- 점수가 높은 조항 순서로 반환.

이 단계는 **단순 키워드/부분문자열 검색**이다. 한국어 의미 임베딩·FAISS는 Step 05 작업으로 별도 진행한다.

실행:

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe app\search_documents.py "휴직에 관한 규정"
```

추가 시험:

```powershell
.\.venv\Scripts\python.exe app\search_documents.py "제46조"
.\.venv\Scripts\python.exe app\search_documents.py "직원 휴직"
.\.venv\Scripts\python.exe app\search_documents.py "승진에 관한 규정"
```

성공하면 검색 키워드와 상위 검색 결과의 조항명/점수/본문 미리보기가 표시된다.

## 9. 실제로 발생한 검색 문제와 해결 과정

### 9-1. 초기 RAG 답변의 부정확한 검색

사용자 질문:

`인사규정에서 휴직에 관한 내용을 알려줘`

당시 API의 실제 `sources`:

```text
id document                         article page
1  인사규정(개정 2026. 6. 9.).hwp   제1조
2  인사규정(개정 2026. 6. 9.).hwp   제3조
3  인사규정(개정 2026. 6. 9.).hwp   제4조
```

모델은 `제4조 ①에 따르면 휴직할 수 있다`는 취지로 답했으나, 원문 제4조에 그런 내용이 있는지 검증된 것은 아니었다. 단순 단어 일치가 정확한 휴직 조항을 우선 찾지 못한 것으로 보여 개선했다.

### 9-2. HWP 추출은 정상인지 먼저 확인

당시 안내한 진단 명령을 그대로 기록한다.

```powershell
.\.venv\Scripts\python.exe -c "import json,pathlib; p=pathlib.Path('data/processed/chunks.json'); d=json.loads(p.read_text(encoding='utf-8')); print('전체 조항 수:',len(d)); print('휴직 포함 조항 수:',sum('휴직' in x['text'] for x in d)); print('휴직 포함 조항:',[(x['article'],x['text'].count('휴직')) for x in d if '휴직' in x['text']][:20])"
```

사용자의 실제 결과:

```text
전체 조항 수: 75
휴직 포함 조항 수: 14
휴직 포함 조항:
[('제3조', 2), ('제8조', 10), ('제22조', 1), ('제27조', 4),
 ('제31조', 1), ('제34조', 3), ('제35조', 4), ('제38조', 1),
 ('제45조', 5), ('제46조', 17), ('제47조', 3), ('제48조', 4),
 ('제54조', 1), ('제60조', 1)]
```

이 결과로 HWP에서 적어도 `휴직`이 포함된 텍스트가 정상적으로 검색 데이터에 들어 있다는 사실을 확인했다. **제46조에 휴직 표현이 17회 있다**는 것은 단어 등장 횟수일 뿐, 질문의 정답 조항을 확정하는 것은 아니다.

### 9-3. 검색 프로그램을 실행했는데 화면에 아무것도 안 나옴

실제 PowerShell 명령:

```powershell
.\.venv\Scripts\python.exe app\search_documents.py "휴직에 관한 규정"
```

실행 후 아무 출력도 없었다. 검색 함수 자체의 문제가 아니라, `search()` 함수만 교체하는 과정에서 `if __name__ == "__main__": main()` 실행 코드가 빠졌을 가능성을 제시했다.

진단:

```powershell
.\.venv\Scripts\python.exe -c "from app.search_documents import search; r=search('휴직에 관한 규정',3); print('검색 결과:',len(r)); print([(x['article'],s) for s,x in r])"
```

- 검색 함수가 결과를 반환하지만 CLI에 출력이 없다면 `main()` 실행 코드 확인.
- 검색 함수 자체가 결과 0이면 `chunks.json` 경로, 질문 키워드, 불용어/조사 처리 확인.

**해결**: `search_documents.py` 전체 소스코드를 다시 제공하고, 파일 하단 실행 코드도 포함했다. 그 후 사용자가 **'성공했어'**라고 보고했다. 현재 GitHub 파일은 `search()` 함수와 `main()`을 모두 포함한다.

## 10. Llama FastAPI와 HWP 검색 연결

현재 실제 API 코드: [app/main.py](../app/main.py).

Step 03과 달라진 동작:

```text
POST /chat (질문)
  ↓
search(question, top_k=3)
  ↓
관련 조항 최대 3개를 [자료 1], [자료 2], [자료 3]으로 묶음
  ↓
시스템 프롬프트: 회사 문서를 근거로, 추측하지 말라고 지시
  ↓
Llama.create_chat_completion(...)
  ↓
{"answer":"...", "sources":[...]}
```

`sources` 항목은 `id`, `document`, `article`, `page`를 포함한다.

현재 `app/main.py`의 주요 사항:
- 모델 `n_ctx=4096`, `n_threads=8`, `n_gpu_layers=0`.
- `max_tokens=512`, `temperature=0.1`.
- `llm_lock`으로 CPU 모델 추론을 직렬화.
- 관련 문서를 찾지 못하면 `등록된 사내 문서에서 관련 내용을 찾지 못했습니다.` 반환.
- 질문에 검색 결과 3개를 제공하므로 출력 출처가 곧 **사실 검증된 인용문**을 뜻하지는 않는다.

**GitHub 버전 전체와 사용자 PC에서 성공한 코드에는 세부 구현 차이가 있을 수 있다.** 이미 작동 중인 PC라면 새 코드를 덮어쓰기 전에 파일을 백업한다.

```powershell
cd D:\AI-Chatbot
Copy-Item .\app\main.py .\app\main_before_sync.py
Copy-Item .\app\search_documents.py .\app\search_documents_before_sync.py
```

## 11. FastAPI 서버 실행

**PowerShell 창 A**:

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

정상적으로 시작하면 `Llama RAG 서버 준비 완료`, `Uvicorn running on http://127.0.0.1:8000` 메시지가 나타난다. 서버가 켜져 있으므로 이 창의 프롬프트는 돌아오지 않는다.

Chrome/Edge 확인:
- 상태: http://127.0.0.1:8000/health
- 질문 API: http://127.0.0.1:8000/docs

`/docs` 화면에서 POST /chat → Try it out → 아래 JSON → Execute.

```json
{
  "question": "인사규정에서 휴직에 관한 내용을 알려줘"
}
```

## 12. PowerShell 5.1 UTF-8 실제 API 테스트

서버 창 A를 그대로 둔 상태에서 **두 번째 PowerShell 창 B**를 연다.

```powershell
cd D:\AI-Chatbot

$body = @{
    question = "인사규정에서 휴직에 관한 내용을 알려줘"
} | ConvertTo-Json

$response = Invoke-WebRequest `
    -Uri "http://127.0.0.1:8000/chat" `
    -Method Post `
    -ContentType "application/json; charset=utf-8" `
    -Body ([System.Text.Encoding]::UTF8.GetBytes($body)) `
    -UseBasicParsing

$json = [System.Text.Encoding]::UTF8.GetString(
    $response.RawContentStream.ToArray()
)

$result = $json | ConvertFrom-Json

$result.answer
$result.sources | Format-Table
```

**검사 대상**: `answer`에 한국어 답변, `sources`에 HWP 문서명과 조항 번호가 출력되는지 확인한다. `page`가 빈 값으로 나오는 것은 현재 HWP 파서가 페이지 정보를 제공하지 않아 정상이다.

**당시 실제 결과**: 답변 반환 성공, 출처 목록 3개 반환 성공. 다만 초기 출처가 제1·3·4조였고 답변의 사실성은 검증되지 않았으므로 이후 검색을 개선했다.

## 13. 자주 발생하는 오류와 우선 조치

| 문제 | 원인 후보 | 해결 |
|---|---|---|
| `No module named olefile` | 다른 Python에 설치됨 | `.venv\Scripts\python.exe -m pip install olefile` |
| `*.hwp` 파일 없음 | 폴더/파일명 오류 | `Get-ChildItem .\data\raw -Filter *.hwp` |
| OLE 검사 False | HWPX 또는 다른 포맷 | 실제 파일 유형 확인 |
| `FileHeader` 없음 | 구형 HWP5 아닌 파일 | 포맷 다시 확인 |
| 추출 결과 빈 텍스트 | 제어문자/압축/표 등 특이 구조 | HWP 원문과 추출 결과 비교, 파서 개선 필요 |
| `chunks.json` 없음 | 청킹 미실행 | `extract_hwp.py` 후 `chunk_documents.py` 실행 |
| 청크 0개 | 추출 데이터·정규식 문제 | `*.hwp.json`의 `text` 확인 |
| 검색 실행해도 아무 출력 없음 | `main()` 누락 | `search()` 직접 호출 검사 |
| 검색 결과 0개 | 키워드 불일치 | `tokenize()`와 `chunks.json` 확인 |
| 휴직 질문에 제1조 상위 | 초기 검색 랭킹 부정확 | 개선된 검색 코드/원문 대조 |
| `/chat` 503 | 모델 로딩 안 됨 | 서버 시작 로그 확인 |
| 한국어 깨짐 | PowerShell 5.1 인코딩 | RawContentStream 바이트를 UTF-8로 디코딩 |
| 답변에 틀린 규정 | 검색 오류/LLM 환각 | 반드시 원문 조항 확인 |

## 14. 처음부터 끝까지 한 번에 실행하는 순서

**이미 데이터가 있고 성공한 PC라면 불필요한 작업을 반복하지 않아도 된다.** 처음 설치할 때는 아래 순서대로 수행한다.

**PowerShell 창 A에서:**

```powershell
cd D:\AI-Chatbot

.\.venv\Scripts\python.exe -m pip install olefile

.\.venv\Scripts\python.exe app\test_hwp.py ".\data\raw\인사규정(개정 2026. 6. 9.).hwp"

.\.venv\Scripts\python.exe app\extract_hwp.py

.\.venv\Scripts\python.exe app\chunk_documents.py

.\.venv\Scripts\python.exe app\search_documents.py "휴직에 관한 규정"

.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**PowerShell 창 B에서:**

```powershell
$body = @{question="인사규정에서 휴직에 관한 내용을 알려줘"} | ConvertTo-Json
$response = Invoke-WebRequest -Uri "http://127.0.0.1:8000/chat" -Method Post -ContentType "application/json; charset=utf-8" -Body ([System.Text.Encoding]::UTF8.GetBytes($body)) -UseBasicParsing
$json = [System.Text.Encoding]::UTF8.GetString($response.RawContentStream.ToArray())
$result = $json | ConvertFrom-Json
$result.answer
$result.sources | Format-Table
```

완료 판정:
1. HWP OLE 구조 확인.
2. JSON 추출과 조항 분할.
3. 휴직 등 질문에 관련된 검색 결과 출력.
4. FastAPI JSON 응답의 `answer` + `sources`.
5. 원문과의 정확도는 사람 검증이 필요함.

**데이터 유출 방지**: `data/`, `models/`, `.env` 등은 `.gitignore` 대상. 회사 인사규정·개인정보·비밀번호는 저장소에 업로드하지 않는다.

**다음**: [Step 05 한국어 임베딩 + FAISS](step05-semantic-search.md). 기존 Step 04 키워드 검색을 보존하고 새 의미 검색을 별도로 검증한다.
