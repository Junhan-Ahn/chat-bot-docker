# 서울에너지공사 AI 챗봇 프런트엔드 (Step 06 UI 선행)

## 실행

**터미널 1 — 기존 FastAPI 백엔드**

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**터미널 2 — 프런트엔드**

압축파일의 `frontend` 폴더를 `D:\AI-Chatbot\frontend`로 복사한 뒤:

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe frontend\server.py
```

브라우저: http://127.0.0.1:8080

## 기능

- 첨부된 Seoul Energy 로고, ChatGPT 스타일의 사이드바 및 대화창
- 새 대화, 이전 대화 선택, 현재 대화 삭제
- Enter 전송, Shift+Enter 줄바꿈, 응답 대기 표시
- `/api/chat` 프록시를 통해 기존 FastAPI `/chat` 호출
- RAG 응답 `sources` 문서명/조항 표시
- 서버 상태 확인 (`/api/health`)
- 모바일 반응형 레이아웃

## 보안 및 한계

- 서버는 `127.0.0.1:8080`에만 바인딩됩니다. 외부 네트워크에 공개하지 마세요.
- 대화 내용은 **현재 브라우저의 localStorage에 저장**됩니다. 공유 PC/민감한 사내 문서에 주의하고, 필요 시 브라우저 사이트 데이터를 삭제하세요.
- AI가 표시한 출처는 검색 결과이며 답변의 사실을 자동 검증한 인용이 아닙니다.
- 현재는 단일 PC POC용이며 사용자 인증/권한관리/감사로그/다중 사용자 기능이 없습니다.
- 모델 응답은 스트리밍이 아닌 완료 후 일괄 표시입니다.
- Step 05 임베딩과 FAISS를 아직 연결하지 않았으며 기존 Step 04 API를 그대로 호출합니다.
