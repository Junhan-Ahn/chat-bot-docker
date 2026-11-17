# Step 05 — 한국어 문장 임베딩 + FAISS 의미 검색

Step 04의 로컬 `data/processed/chunks.json`을 재사용합니다. 기존 키워드 검색과 FastAPI는 그대로 유지하고 **독립 실행되는 의미 검색**을 추가합니다.

## 개발환경

Windows / Python 3.11 / CPU / RAM 16GB. 한국어 모델 `jhgan/ko-sroberta-multitask` 및 FAISS CPU. 최초 모델 다운로드에는 인터넷이 필요합니다. 운영 전 모델·라이브러리 라이선스와 사내 보안 정책을 확인합니다.

## 설치

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe -m pip install -r requirements-step05.txt
```

## 인덱스 생성

```powershell
.\.venv\Scripts\python.exe app\build_embeddings.py
```

모델은 `models/ko-sroberta-multitask/`, 인덱스와 메타데이터는 `data/index/`에 저장합니다. 둘 다 Git에서 제외합니다.

## 검색

```powershell
.\.venv\Scripts\python.exe app\semantic_search.py "질병으로 장기간 출근할 수 없을 때"
.\.venv\Scripts\python.exe app\semantic_search.py "개인 사정으로 회사를 쉬고 싶습니다"
.\.venv\Scripts\python.exe app\semantic_search.py "직원이 휴직할 수 있는 조건"
```

## 검증과 한계

- 이 GitHub 코드는 **사용자 PC에서 아직 실행 검증되지 않았습니다**.
- 출력 유사도는 확률이나 정답률이 아닙니다.
- 인사규정 원문, 인덱스 및 메타데이터는 GitHub에 업로드하지 않습니다.
- 이 단계에서는 **FastAPI /chat 경로를 변경하지 않았습니다**. 의미 검색 결과 확인 후 기존 키워드 검색과 결합하고 API에 연동할 예정입니다.
