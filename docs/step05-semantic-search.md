# Step05 — 한국어 임베딩과 FAISS 의미 검색

Step04에서 만든 로컬 data/processed/chunks.json을 사용해 FAISS 인덱스를 생성하고, 동일한 질문으로 키워드 검색과 의미 검색을 비교한다. 검증 범위는 PowerShell에서 독립적으로 실행하는 의미 검색이다. 챗봇 FastAPI /chat은 이 단계에서 기존 키워드 검색을 사용한다.

## 1. 실행 파일과 입력 확인

작업 환경은 Windows, Python 3.11.9, CPU, RAM 16GB다. 임베딩 모델은 jhgan/ko-sroberta-multitask를 사용한다. 이번 검증에서 입력은 HWP 119개를 처리한 청크 3,655개였다.

GitHub main의 아래 세 파일을 D:\AI-Chatbot 아래의 같은 경로에 둔다. 이번에는 GitHub와 내용이 같은 기존 체크아웃에서 세 파일을 복사했다.

- [requirements-step05.txt](../requirements-step05.txt)
- [app/build_embeddings.py](../app/build_embeddings.py)
- [app/semantic_search.py](../app/semantic_search.py)

~~~powershell
Set-Location D:\AI-Chatbot
$python = '.\.venv\Scripts\python.exe'
& $python --version
Get-Item .\requirements-step05.txt, .\app\build_embeddings.py, .\app\semantic_search.py, .\data\processed\chunks.json
~~~

## 2. 라이브러리 설치

~~~powershell
& $python -m pip install -r .\requirements-step05.txt
& $python -c "import sentence_transformers, faiss, numpy; print(sentence_transformers.__version__, faiss.__version__, numpy.__version__)"
~~~

| 패키지 | 실제 확인 버전 |
|---|---|
| sentence-transformers | 5.7.0 |
| faiss-cpu | 1.16.0 |
| numpy | 2.4.6 |

첫 설치 시 pip가 출력 없이 끝났고 import 검사에서 ModuleNotFoundError가 발생했다. 기존 requirements 파일에서 실제 줄바꿈 자리에 문자 그대로의 역슬래시+n이 저장돼 전체가 한 줄 주석으로 읽혔다. 패키지를 실제 줄바꿈으로 구분해 로컬과 GitHub 파일을 수정한 뒤 재설치했고 세 라이브러리의 import를 확인했다. [수정 커밋](https://github.com/Junhan-Ahn/chat-bot/commit/f506ffb5f5ec0b3c8ffb373aa721f238ed508a26)

## 3. FAISS 인덱스 생성

~~~powershell
& $python .\app\build_embeddings.py
Get-Item .\data\index\documents.faiss, .\data\index\metadata.json |
    Select-Object Name, Length
~~~

처음 실행할 때는 Hugging Face에서 모델 파일을 받으므로 인터넷 연결이 필요하다. 모델은 models/ko-sroberta-multitask/에 저장된다. 코드에서는 각 조각의 조항 번호와 본문을 합쳐 CPU에서 최대 8개씩 임베딩한다. 정규화된 float32 벡터를 FAISS IndexFlatIP에 넣고, 같은 순서의 원문 조각을 메타데이터에 저장한다. 질의 벡터도 정규화하므로 검색의 내적 점수는 코사인 유사도다.

| 항목 | 실제 결과 |
|---|---:|
| 처리 배치 | 457/457 |
| 임베딩 진행 표시 시간 | 2분 30초 |
| 벡터 차원 | 768 |
| 등록 조각 | 3,655개 |
| documents.faiss | 11,228,205바이트 |
| metadata.json | 3,581,004바이트 |

Step04에서 chunks.json을 갱신하면 인덱스를 다시 생성한다. documents.faiss와 metadata.json은 같은 실행에서 생성된 쌍을 사용한다. 사내 원본, 추출 데이터, 모델, 인덱스 및 메타데이터는 로컬에서 관리한다.

## 4. 키워드 검색과 의미 검색 비교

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

| 실습 질문 | Step04 상위 결과 | Step05 상위 결과 |
|---|---|---|
| 직원이 질병으로 휴직할 수 있는 조건 | 1~3위가 인사규정 시행내규의 다른 규정과의 관계 조항이었다. | 1~3위에 인사규정의 휴직 및 휴직기간 제46조가 나왔다. 1위 유사도는 0.7013이었다. |
| 몸이 아파서 당분간 회사에 나오기 어려워요 | 상위 5개가 모두 출자회사 관리규정의 조항이었다. | 1~4위에 서로 다른 개정본의 취업규칙 병가 제27조가 나왔다. 유사도는 0.5175로 같았고, 5위는 인사규정 휴직 제46조였다. |

두 질문 모두 의미 검색에서 관련 조항이 1위에 올라왔다. 특히 두 번째는 질문에 병가라는 표현이 없어도 후보를 찾은 사례다. 두 문항의 검색 결과를 확인한 실습이며, 전체 정확도를 측정한 결과는 아니다. 유사도는 정답 확률이 아니고 Step04의 키워드 점수와 척도가 다르다.

## 5. 남은 검증과 다음 단계

- 같은 조항의 복사본과 이전 개정본이 상위 결과를 반복해서 차지했다. 후속 연동에서 원문과 시행일을 대조해 현행본을 식별하고, 같은 조항의 중복이 답변 근거를 차지하지 않도록 처리한다.
- 관련성이 낮은 질문에도 현재 의미 검색은 가까운 후보를 반환한다. 문서에 없는 질문을 포함해 답변에 사용할 근거가 충분한지 판단하는 방법을 검증한다.
- PowerShell에서 인덱스 생성과 두 검색 방식의 비교를 완료했다. 다음 단계는 키워드와 의미 검색을 조합해 FastAPI /chat에 연결하고, 브라우저에서 답변·출처·근거 부족 응답을 검증하는 것이다.
