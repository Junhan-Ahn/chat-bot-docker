# Step05 상세 실습 — 한국어 임베딩과 FAISS 의미 검색

Windows PowerShell에서 Step04의 HWP 검색 데이터를 사용해 의미 검색을 구성하고, 같은 질문을 두 검색 방식에 입력해 결과를 비교한다. [Step05 요약](step05-semantic-search.md) · [Step04 상세 실습](Step04_detail.md)

## 1. 무엇을 만들었나

Step04는 질문에서 뽑은 검색어와 조항 번호를 기준으로 관련 본문을 찾는다. Step05에서는 질문 전체와 문서 조각을 같은 한국어 임베딩 모델에 넣어 숫자 벡터로 만들고, FAISS가 가까운 조각을 찾는다. 예를 들어 질문에 «병가»라는 단어가 없어도 병가 조항을 후보로 찾을 수 있다.

~~~text
인덱스 생성
Step04 chunks.json → 조항 번호 + 본문 → 한국어 임베딩
  ├─ documents.faiss → 문서 벡터
  └─ metadata.json   → 같은 순서의 문서명·조항·본문

질문 검색
질문 → 같은 임베딩 모델 → FAISS 상위 후보 → 메타데이터에서 조항 복원
~~~

이 단계는 사내 데이터로 모델을 학습하는 작업 없이 진행한다. 문서와 질문의 임베딩은 로컬 CPU에서 계산한다. 첫 설치와 모델 다운로드에는 인터넷 연결이 필요하다. 챗봇의 FastAPI /chat은 이 실습에서 수정하지 않았다.

## 2. PowerShell에서 준비

프로젝트 폴더와 가상환경을 확인한다. [설치 목록](../requirements-step05.txt), [인덱스 생성 코드](../app/build_embeddings.py), [의미 검색 코드](../app/semantic_search.py)를 로컬 프로젝트의 동일 경로에 둔다. 이번에는 기존 체크아웃에서 3개 파일을 복사했다.

~~~powershell
Set-Location D:\AI-Chatbot
$python = '.\.venv\Scripts\python.exe'
& $python --version

Get-Item -LiteralPath .\requirements-step05.txt, .\app\build_embeddings.py,
    .\app\semantic_search.py, .\data\processed\chunks.json |
    Select-Object FullName, Length

$chunks = Get-Content -LiteralPath .\data\processed\chunks.json -Raw -Encoding UTF8 |
    ConvertFrom-Json
"조각 수 $($chunks.Count)"
"문서 수 $(@($chunks.source | Sort-Object -Unique).Count)"
~~~

2026년 12월 1일 실습에서 Python은 3.11.9였고, Step04 입력은 HWP 119개에서 만든 청크 3,655개였다.

## 3. 패키지 설치와 오류 해결

~~~powershell
& $python -m pip install -r .\requirements-step05.txt
if ($LASTEXITCODE -ne 0) { throw 'Step05 package installation failed.' }

& $python -c "import sentence_transformers, faiss, numpy; print(sentence_transformers.__version__, faiss.__version__, numpy.__version__)"
~~~

실제 확인한 버전은 Sentence Transformers 5.7.0, FAISS CPU 1.16.0, NumPy 2.4.6이었다.

첫 시도에서는 pip가 출력 없이 종료됐고, 확인 명령이 ModuleNotFoundError를 반환했다. 원래 설치 목록에는 줄바꿈 대신 문자 그대로의 역슬래시와 n이 들어 있었다. 첫 문자가 주석 기호라 pip가 이 한 줄을 모두 건너뛰었다.

~~~powershell
Get-Content -LiteralPath .\requirements-step05.txt
& $python -m pip show sentence-transformers faiss-cpu numpy
~~~

주석과 패키지 3개가 각각 다른 줄이어야 한다. 수정된 파일을 사용해 설치를 다시 실행한 뒤 세 라이브러리가 모두 import되는 것을 확인했다. [줄바꿈 수정 커밋](https://github.com/Junhan-Ahn/chat-bot/commit/f506ffb5f5ec0b3c8ffb373aa721f238ed508a26)

## 4. 인덱스 생성과 확인

~~~powershell
& $python .\app\build_embeddings.py

Get-Item -LiteralPath .\data\index\documents.faiss, .\data\index\metadata.json |
    Select-Object Name, Length

& $python -c "import faiss,json; from pathlib import Path; p=Path('data/index'); i=faiss.read_index(str(p/'documents.faiss')); m=json.loads((p/'metadata.json').read_text(encoding='utf-8')); assert i.ntotal==len(m); print('dimension',i.d,'index',i.ntotal,'metadata',len(m))"
~~~

스크립트는 jhgan/ko-sroberta-multitask 모델을 처음 내려받은 뒤 models/ko-sroberta-multitask에 저장한다. 비어 있지 않은 조각의 조항 번호와 본문을 합쳐 최대 8개씩 벡터로 변환하고, 정규화한 float32 벡터를 FAISS IndexFlatIP에 추가한다. 검색 시 질문 벡터도 정규화하므로 FAISS의 내적이 코사인 유사도가 된다. 검색 결과의 위치를 사용해 같은 순서로 저장된 메타데이터에서 문서명, 조항, 본문을 읽는다.

| 확인 항목 | 실제 결과 |
|---|---:|
| 임베딩 배치 | 457 / 457 |
| 진행 표시 시간 | 2분 30초 |
| 벡터 차원 | 768 |
| 인덱스에 등록된 조각 | 3,655개 |
| documents.faiss 크기 | 11,228,205바이트 |
| metadata.json 크기 | 3,581,004바이트 |

두 출력 파일은 같은 실행에서 생성한 쌍을 사용한다. 문서를 추가하거나 Step04의 chunks.json을 다시 만들었을 때는 인덱스를 다시 생성한다. 항목 수가 같아도 서로 다른 실행의 파일을 섞으면 인덱스 위치와 원문이 어긋날 수 있다.

## 5. 같은 질문으로 두 검색 비교

~~~powershell
$questions = @(
    '직원이 질병으로 휴직할 수 있는 조건'
    '몸이 아파서 당분간 회사에 나오기 어려워요'
)

foreach ($question in $questions) {
    Write-Host '=== Step04 키워드 검색 ==='
    & $python .\app\search_documents.py $question
    Write-Host '=== Step05 의미 검색 ==='
    & $python .\app\semantic_search.py $question
}
~~~

| 질문 | Step04 실제 결과 | Step05 실제 결과 |
|---|---|---|
| 직원이 질병으로 휴직할 수 있는 조건 | 1~3위가 인사규정 시행내규 제2조의 다른 규정과의 관계였다. | 1~3위에 인사규정 제46조 휴직 및 휴직기간이 나왔다. 1위 유사도는 0.7013이었다. |
| 몸이 아파서 당분간 회사에 나오기 어려워요 | 상위 5개에 출자회사 관리규정 조항이 나왔다. | 취업규칙 제27조 병가가 여러 개정본에서 1~4위를 차지했다. 유사도는 모두 0.5175였다. 5위는 인사규정 제46조였다. |

두 질문 모두 의미 검색이 관련 조항을 1위에 올렸다. 특히 두 번째 질문에서 규정 용어를 직접 쓰지 않아도 병가 조항이 검색됐다. 이 결과는 두 질문의 실습 결과이며, 전체 검색 정확도를 측정한 수치는 아니다.

검색을 검증할 때는 점수보다 문서명, 조항, 질문에 답할 수 있는 본문이 있는지를 먼저 본다. 유사도 0.7013을 정답률 70.13%로 해석할 수 없으며, Step04 키워드 점수와 수치를 직접 비교할 수도 없다. 터미널에는 본문 앞 200자만 표시되므로, 조항의 조건이나 예외를 확인할 때는 원문까지 읽는다. 모델 입력 길이 때문에 긴 청크의 뒤쪽 내용이 벡터에 충분히 반영되지 않을 수도 있다.

## 6. 문제를 확인하는 순서

| 현상 | 확인 사항 |
|---|---|
| 패키지 설치가 출력 없이 끝남 | requirements-step05.txt가 실제 여러 줄인지 확인하고 같은 가상환경에서 pip show를 실행한다. |
| 모델을 읽거나 내려받지 못함 | 처음 실행이면 다운로드 연결을 확인한다. 이후 실행이면 모델 폴더에 필요한 파일이 모두 있는지 확인한다. |
| 인덱스 또는 메타데이터 파일이 없음 | 프로젝트 루트에서 build_embeddings.py를 실행하고 마지막 완료 문구를 확인한다. |
| 인덱스와 메타데이터 개수가 다름 | 두 파일을 한 번의 인덱스 생성으로 다시 만든다. |
| 같은 조항이 검색 결과에 여러 번 나옴 | 파일명과 실제 개정일·시행일을 비교해 복사본과 이전 개정본을 식별한다. |
| 문서에 없는 질문에도 목록이 나옴 | 현재 구현은 입력 범위에서 가장 가까운 후보를 최대 5개 반환한다. 후보 본문이 실제 질문의 근거가 되는지 확인한다. |

## 7. 완료 범위와 Step06

이 실습에서 설치, 인덱스 생성, 두 질문의 검색 비교를 PowerShell에서 완료했다. 사내 원본과 검색 데이터, 모델, 인덱스 및 메타데이터는 로컬에서 관리한다.

Step06에서는 검색 두 방식을 조합해 /chat에 연결한다. 상위 결과의 복사본과 여러 개정본을 정리한 뒤, 실제 챗봇 화면에서 답변의 근거 조항과 문서 링크를 확인한다. 확인할 근거가 부족한 질문도 함께 검증한다.
