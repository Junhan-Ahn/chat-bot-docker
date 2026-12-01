# Step04 — HWP 문서 100개 이상 일괄 추출·조항 분할·키워드 검색·Llama RAG

Windows PowerShell 5.1, Python 3.11, CPU용 Llama 환경 기준이다. D:\AI-Chatbot\data\raw에 모은 문서를 일괄 처리해 검색용 청크를 만들고 FastAPI /chat까지 확인한다. 회사 문서로 모델을 다시 학습시키는 과정은 없다.

기존 인사규정 한 건에서 확인한 75개 청크는 당시 실습 결과다. 여러 문서에서는 입력 수, 추출 성공·실패 수, 반영된 문서 수, 전체 청크 수를 각각 확인한다.

## 1. 원본 준비와 수량 확인

원본을 data/raw 바로 아래에 둔다. data/documents에 내려받은 파일은 사용할 원본을 골라 복사한다. 같은 규정의 개정본을 함께 넣으면 각 파일이 별도 출처로 검색된다. 현행 규정만 사용할 때는 현행본만 입력에 넣는다.

~~~powershell
Set-Location D:\AI-Chatbot
New-Item -ItemType Directory -Path .\data\raw -Force | Out-Null
Get-ChildItem -LiteralPath .\data\raw -File |
    Group-Object Extension | Select-Object Name, Count
~~~

현재 추출 대상은 HWP 5 OLE 형식의 .hwp 파일이다. .hwpx, PDF, DOCX 등은 보고서의 제외 목록에 남는다. 이 형식도 검색 범위에 넣으려면 HWP 5 복사본으로 변환해 확인하거나 해당 형식용 추출기가 필요하다. 하위 폴더의 파일은 별도 목록에 집계된다. 이름이 같은 파일을 한 폴더에 모을 경우 개정일 등을 붙여 구분한다.

회사 문서 원본, 본문이 들어 있는 추출 JSON과 청크, 일괄 처리 보고서는 로컬에서 관리한다.

## 2. 환경 확인

~~~powershell
$python = '.\.venv\Scripts\python.exe'
& $python --version
& $python -m pip install olefile
if ($LASTEXITCODE -ne 0) { throw 'olefile installation failed.' }
~~~

현재 [HWP 추출 스크립트](../app/extract_hwp.py)를 직접 실행하면 data/documents를 읽는다. [조항 분할 스크립트](../app/chunk_documents.py)를 직접 실행하면 data/processed에 있는 기존 HWP JSON까지 읽는다. 아래 배치는 추출 함수와 분할기를 그대로 호출하면서 이번 실행의 입력·출력 경로를 지정한다. 기존 코드와 예전 추출물을 수정할 필요가 없다.

## 3. 일괄 추출과 조항 분할

위에서 $python을 설정한 PowerShell 창에 아래 블록을 붙여넣는다. 기본값은 HWP 추출에 하나라도 실패하면 기존 검색용 chunks.json을 유지한다. 실패 목록을 검토하고 성공한 파일만 반영하기로 한 경우에는 ALLOW_PARTIAL을 True로 설정한다.

~~~powershell
@'
from datetime import datetime
import json
from pathlib import Path
from tempfile import mkdtemp

from app.extract_hwp import extract_hwp
from app import chunk_documents

ALLOW_PARTIAL = False
raw = Path("data/raw")
processed = Path("data/processed")
if not raw.is_dir():
    raise SystemExit("Missing data/raw directory.")

files = sorted((p for p in raw.iterdir() if p.is_file()), key=lambda p: p.name.casefold())
targets = [p for p in files if p.suffix.lower() == ".hwp"]
excluded = [p.name for p in files if p.suffix.lower() != ".hwp"]
nested = sorted(p.relative_to(raw).as_posix() for p in raw.rglob("*") if p.is_file() and p.parent != raw)

processed.mkdir(parents=True, exist_ok=True)
run = Path(mkdtemp(prefix="step04-" + datetime.now().strftime("%Y%m%d-%H%M%S") + "-", dir=processed))
report_file = run / "report.json"
report = {
    "top_level_files": len(files),
    "hwp_candidates": len(targets),
    "excluded_non_hwp": excluded,
    "excluded_nested": nested,
    "extracted": [],
    "failed": [],
    "documents_in_chunks": 0,
    "chunks": 0,
    "published": False,
}

def save_report():
    report_file.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

print("Run:", run)
print(f"Top-level files: {len(files)} / HWP candidates: {len(targets)}")
for number, path in enumerate(targets, 1):
    try:
        text = extract_hwp(path)
        # Combine UTF-16 surrogate pairs and replace any unpaired units.
        text = text.encode("utf-16-le", "surrogatepass").decode("utf-16-le", errors="replace")
        if not text.strip():
            raise ValueError("No body text extracted")
        record = [{"source": path.name, "page": None, "text": text}]
        (run / f"{path.stem}.hwp.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except Exception as exc:
        report["failed"].append({"file": path.name, "error": str(exc)})
        print(f"[{number}/{len(targets)}] FAIL {path.name}")
    else:
        report["extracted"].append(path.name)
        print(f"[{number}/{len(targets)}] OK   {path.name}")

save_report()
print("Report:", report_file)
print(f'Extracted: {len(report["extracted"])} / Failed: {len(report["failed"])}')
print(f'Excluded non-HWP: {len(excluded)} / Excluded nested: {len(nested)}')
if not report["extracted"] or (report["failed"] and not ALLOW_PARTIAL):
    raise SystemExit("Batch stopped. Existing search chunks were kept.")

chunk_documents.INPUT_DIR = run
chunk_documents.OUTPUT_FILE = run / "chunks.json"
chunk_documents.main()

candidate = chunk_documents.OUTPUT_FILE
chunks = json.loads(candidate.read_text(encoding="utf-8"))
sources = {item["source"] for item in chunks if item["text"].strip()}
report["documents_in_chunks"] = len(sources)
report["chunks"] = len(chunks)
save_report()
if sources != set(report["extracted"]) or not chunks or any(not item["text"].strip() for item in chunks):
    raise SystemExit("Chunk coverage check failed. Existing search chunks were kept.")

candidate.replace(processed / "chunks.json")
report["published"] = True
save_report()
print(f"Indexed documents: {len(sources)} / Chunks: {len(chunks)}")
print("Published:", processed / "chunks.json")
'@ | & $python -X utf8 -

if ($LASTEXITCODE -ne 0) {
    Write-Warning 'Batch did not complete. Review the run report before testing the search.'
}
~~~

파일별로 본문을 추출하고 실행별 폴더 data/processed/step04-.../에 JSON 한 개씩 저장한다. 분할기는 이번 실행의 JSON만 읽어 제1조·제2조 같은 표기를 기준으로 나눈다. 조항 표기가 없는 문서는 본문 전체를 하나의 청크로 남긴다. 청크에는 원본 파일명, 조항, 본문이 포함된다. 현재 HWP 파서의 page 값은 null이다. 검사에 통과한 청크 파일을 data/processed/chunks.json으로 교체한다.

## 4. 일괄 처리 검증

콘솔의 Report 경로에 있는 report.json을 연다. 작업 실행 직후에는 아래 명령으로 가장 최근 실행을 찾을 수 있다.

~~~powershell
$run = Get-ChildItem -LiteralPath .\data\processed -Directory -Filter 'step04-*' |
    Sort-Object Name -Descending | Select-Object -First 1
$report = Get-Content -LiteralPath (Join-Path $run.FullName 'report.json') -Raw -Encoding UTF8 |
    ConvertFrom-Json
$report | Select-Object top_level_files, hwp_candidates, documents_in_chunks, chunks, published
"Extracted: $($report.extracted.Count) / Failed: $($report.failed.Count)"
$report.failed | Format-Table file, error -Wrap
$report.excluded_non_hwp
$report.excluded_nested
~~~

| 확인 항목 | 완료 기준 |
|---|---|
| 입력 수 | top_level_files가 실제 입력 목록과 일치한다. |
| 추출 수 | HWP 후보 수가 추출 성공 수와 실패 수의 합과 일치한다. |
| 누락 | 실패 파일, 지원 외 형식, 하위 폴더 목록에서 필요한 문서가 빠지지 않았는지 확인한다. |
| 출처 반영 | documents_in_chunks가 추출 성공 수와 같고 published가 true다. |
| 청크 수 | chunks가 0보다 크다. 문서당 청크 수는 조항 수와 머리말 유무에 따라 달라진다. |

예를 들어 HWP 105개와 HWPX 12개 중 HWP 2개가 실패하면 입력 117개, HWP 후보 105개, 성공 103개, 실패 2개, 형식 제외 12개다. 기본 설정에서는 기존 검색 데이터를 유지한다. 두 HWP의 문제를 해결한 뒤 다시 실행하거나, 일부 문서만 반영하기로 선택한 후 실제 반영 수를 확인한다.

개정일이 다른 문서, 표나 별표가 많은 문서, 청크가 하나뿐인 문서를 골라 원본과 추출 JSON을 비교한다. 파일 수가 일치해도 표나 본문의 일부가 빠질 수 있으므로, 검색에서 중요한 내용이 실제로 추출됐는지 확인한다.

## 5. 키워드 검색 검증

~~~powershell
& $python app\search_documents.py "인사규정 휴직"
& $python app\search_documents.py "회계 지출 증빙"
& $python app\search_documents.py "안전보건 교육"
~~~

질문마다 원문에서 기대하는 문서와 조항을 먼저 적고, 상위 검색 결과의 문서명·조항·본문과 대조한다. 여러 문서에 같은 조항 번호가 있으면 조항 번호만으로 판정하기 어렵다. Step04 검색은 본문 키워드와 조항 번호로 점수를 매기므로 문서명을 질문에 붙여도 해당 파일로 검색 범위가 제한되지는 않는다. 문서에 없는 질문도 시험해 관련 없는 후보가 나오는지 확인한다. [키워드 검색 코드](../app/search_documents.py)

## 6. 백엔드 실행과 API 확인

PowerShell 창 A에서 프로젝트 루트로 이동하고 서버를 시작한다. Step03에서 준비한 로컬 GGUF 모델을 사용한다.

~~~powershell
Set-Location D:\AI-Chatbot
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

PowerShell 창 B에서 상태와 한국어 응답을 확인한다.

~~~powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/health'
$body = @{ question = '인사규정에 나온 휴직 사유를 알려줘' } | ConvertTo-Json
$bytes = [System.Text.Encoding]::UTF8.GetBytes($body)
$response = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/chat' -Method Post -ContentType 'application/json; charset=utf-8' -Body $bytes -UseBasicParsing
$result = [System.Text.Encoding]::UTF8.GetString($response.RawContentStream.ToArray()) |
    ConvertFrom-Json
$result.answer
$result.sources | Format-Table
~~~

/chat은 검색 상위 조각을 최대 3개 가져와 각각 본문 앞 1,500자까지 Llama에 전달한다. sources의 document와 article을 실제 조항과 대조하고, answer가 원문의 조건과 예외를 빠뜨리지 않았는지 확인한다. 키워드 검색 결과가 0개일 때는 출처가 빈 목록으로 반환된다. [FastAPI 코드](../app/main.py)

## 7. 프런트엔드 실행과 브라우저 확인

위에서 시작한 백엔드 창 A를 그대로 켜 둔다. 프런트엔드는 똑같은 프로젝트에서 별도 프로세스로 실행한다. 브라우저는 8080번 포트의 프런트엔드에 접속하고, 프런트엔드가 8000번 포트의 백엔드로 요청을 전달한다.

~~~text
Chrome → 프런트엔드 :8080 → FastAPI :8000 → 사내 문서 검색 + 로컬 Llama
           GET  /api/health → GET  /health
           POST /api/chat   → POST /chat
~~~

### 7-1. 이 PC에서 접속할 주소 확인

현재 [frontend/server.py](../frontend/server.py)의 실제 수신 주소는 211.60.255.73:8080이다. 시작 메시지에는 127.0.0.1:8080이 표시되므로, 주소가 서로 다를 수 있다.

- 현재 PC에 211.60.255.73이 할당되어 있고 그 주소를 사용하려는 경우에는 파일 그대로 실행하고 Chrome에서 http://211.60.255.73:8080/ 을 연다.
- 같은 PC에서만 시험할 경우에는 로컬 frontend/server.py 끝부분을 아래와 같이 수정한다. 기존 211.60.255.73 서버 시작 줄을 제거하고, 아래 서버 시작 줄 하나를 if 블록 안에 들여쓰기한다. 수정 후 Chrome 주소는 http://127.0.0.1:8080/ 이다.

~~~python
if __name__ == '__main__':
    print('서울에너지공사 챗봇 프런트엔드: http://127.0.0.1:8080')
    print('AI 백엔드:', BACKEND)
    ThreadingHTTPServer(('127.0.0.1', 8080), Handler).serve_forever()
~~~

### 7-2. 프런트엔드 시작

백엔드와 별도로 **PowerShell 창 C**를 열어 실행한다.

~~~powershell
Set-Location D:\AI-Chatbot
$env:CHATBOT_BACKEND = 'http://127.0.0.1:8000'
.\.venv\Scripts\python.exe .\frontend\server.py
~~~

CHATBOT_BACKEND는 프런트엔드가 요청을 전달할 백엔드 주소다. 위 주소는 6절에서 실행한 FastAPI와 일치한다. 이 창도 켜 둔다. frontend/index.html을 파일로 직접 열면 프록시 경로가 동작하지 않으므로 Chrome에서 앞서 확인한 HTTP 주소를 연다.

### 7-3. 화면에서 전체 흐름 검증

1. 새 탭에서 프런트엔드 주소를 열고 화면에 **AI 서버 연결됨**이 표시되는지 확인한다. 로컬 주소를 사용한다면 http://127.0.0.1:8080/api/health 에서 model_loaded가 true인지 직접 확인할 수도 있다.
2. 인사·회계·안전 등 서로 다른 문서로 답할 수 있는 질문을 하나씩 보낸다.
3. 화면에 한국어 답변과 문서명·조항이 표시되는지 확인하고, 실제 원문과 대조한다. 출처가 화면에 표시되려면 백엔드 응답에 sources가 있어야 한다.
4. 시험을 끝내려면 서버를 실행한 창 A와 창 C에서 각각 Ctrl+C를 누른다.

| 증상 | 확인 사항 |
|---|---|
| 프런트엔드 시작 시 WinError 10049 | 설정한 IP가 이 PC에 할당되어 있는지 확인한다. 같은 PC에서 시험한다면 7-1의 127.0.0.1 설정을 사용한다. |
| WinError 10048 | 다른 서버가 8000 또는 8080을 이미 사용 중인지 확인한다. |
| 페이지는 열리지만 AI 서버 연결 안 됨 또는 502 | 먼저 http://127.0.0.1:8000/health 를 확인한 뒤 프런트엔드가 사용하는 CHATBOT_BACKEND 주소를 확인한다. |
| 답변은 나오지만 출처가 비어 있음 | 6절의 API 테스트로 sources를 확인하고 키워드 검색 결과를 점검한다. |

## 8. 데이터 갱신과 오류 대응

| 증상 | 확인 사항 |
|---|---|
| No module named olefile | 프로젝트 .venv의 Python으로 라이브러리를 설치했는지 확인한다. |
| HWP 후보 0개 | data/raw 바로 아래 파일의 확장자와 하위 폴더 목록을 확인한다. |
| 추출 실패 또는 빈 본문 | 보고서에서 파일별 오류를 보고 암호화, 손상, 실제 HWP 형식 여부를 점검한다. |
| 문서는 있는데 청크가 너무 적음 | 실행 폴더의 추출 JSON에서 조항 표기와 본문을 확인한다. |
| 이전 규정이 검색됨 | 보고서의 published 값과 data/raw의 개정본 목록을 확인한다. 실패로 게시가 중단되면 기존 검색 파일이 계속 사용된다. |
| 검색 점수는 높지만 조항이 틀림 | 키워드 CLI에서 어떤 문서가 올라왔는지 보고 원문과 비교한다. |
| API가 시작되지 않음 | 서버 콘솔에서 GGUF 경로, 모델 로딩, 포트 오류를 확인한다. |

원본을 추가·교체·제외하면 같은 배치를 다시 실행한다. 이전 실행 폴더의 JSON은 이번 청크에 합쳐지지 않는다. 입력 누락을 점검하고, 여러 분야의 검색 결과와 브라우저 답변의 출처를 원문과 대조하면 Step04 검증이 끝난다.

## 9. 실제 작업 기록 — 2026-12-01

### 서버 연결과 실행

| 확인한 현상 | 조치와 결과 |
|---|---|
| 챗봇 화면에서 WinError 10061 | 당시 프런트엔드는 열렸지만, 연결 대상인 127.0.0.1:8000에서 백엔드 연결을 받지 않았다. 프런트엔드와 같은 PC에서 FastAPI를 실행하고 CHATBOT_BACKEND 주소를 맞췄다. |
| 백엔드 시작 시 Errno 10048 | Llama 로드는 완료됐으나 8000번 포트가 사용 중이었다. 테스트용으로 띄웠던 프로세스를 종료한 후 다시 실행했고, Uvicorn이 127.0.0.1:8000에서 시작했다. 충돌 당시 포트 소유 프로세스는 특정하지 못했다. |
| 8000번 포트의 GET /, /favicon.ico에서 404 | 8000번은 FastAPI용이다. /health가 status=ok, model_loaded=true를 반환하는 것을 확인했다. 챗봇 화면은 실제 프런트엔드 수신 주소의 8080번 포트에서 연다. |
| 화면에서 «등록된 사내 문서에서 관련 내용을 찾지 못했습니다.» 반환 | 프런트엔드의 질문이 백엔드까지 전달됐고 검색 결과가 빈 상태였다. 아래에서 데이터와 검색어 처리 원인을 확인했다. |

### 데이터 일괄 반영과 휴가 검색

- 반영 전에는 인사규정 한 건의 청크 75개만 검색하고 있었다. data/raw에 원본을 복사하는 것만으로는 검색용 chunks.json이 갱신되지 않는다.
- data/raw의 파일은 131개였다. HWP 119개, HWPX 5개, PDF 4개, XLSX 3개였다. Step04의 HWP 5 배치에는 HWP 119개를 사용했다.
- 첫 배치에서는 HWP 104개가 성공했고 15개는 추출한 문자열의 UTF-16 서로게이트 때문에 UTF-8 JSON 저장에 실패했다. 위 3절의 변환을 적용해 유효한 쌍은 문자로 합치고 짝이 없는 단위는 대체 문자로 바꿨다. 재실행에서 HWP 119개 모두 추출했고, 119개 출처의 청크 3,655개를 로컬 data/processed/chunks.json에 반영했다. 이는 처리 및 반영 수이며, 문서 전체의 추출 품질은 원문 대조로 확인한다.
- 기존 키워드 검색은 붙여 쓴 «휴가제도»를 통째로 찾았다. «휴가»만 입력했을 때는 조사 제거가 마지막 «가»를 잘라 검색어가 사라졌다. D:\AI-Chatbot의 app/search_documents.py에서 «휴가제도»를 «휴가»로 검색하고, «휴가» 원형을 보존하도록 수정했다.
- 일반 휴가 질문은 휴가가 검색된 취업규칙 중 파일명에 표시된 개정일이 가장 최근인 문서를 우선 사용하도록 했다. 로컬 검색 함수로 «휴가제도», «휴가 제도», «휴가»를 각각 시험했고, 모두 취업규칙(개정 2026. 4. 1.)의 제24조·제41조·제25조가 반환됐다. 이 결과는 이번 입력 목록을 기준으로 한 것이다.

### 이어서 확인할 항목

백엔드를 재시작한 다음 프런트엔드에서 «휴가제도»를 다시 질문한다. 화면에 표시되는 출처와 생성 답변을 원문 조항에 대조한다. 작업 기록 작성 시점에는 검색 함수의 반환까지만 확인했다. 휴가 검색 코드와 생성 데이터는 로컬에 반영했고, 이번 GitHub 변경은 이 작업 기록과 배치 문서에 한정된다.

### 답변 출처에서 문서 보기

챗봇 답변 아래의 문서명과 조항 링크를 누르면 추출 본문이 별도 창에 열리고 해당 조항이 강조된다. 별도 창이 막히면 브라우저의 일반 새 탭 동작을 사용한다. 이번 코드 반영 후에는 백엔드와 프런트엔드를 한 번 다시 시작하고 챗봇 페이지를 새로고침한다. 출처 화면은 각 PC의 로컬 chunks.json을 사용한다.

다음 [Step05 한국어 임베딩 및 FAISS 의미 검색](step05-semantic-search.md)은 이번에 만든 data/processed/chunks.json을 재사용한다.
