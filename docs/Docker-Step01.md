# Docker Step 01 — Linux 실행 설정 준비

Windows에서 동작하는 `D:\chat-bot-docker`의 소스코드를 Linux CPU 컨테이너에서도 실행할 수 있도록 프런트엔드 수신 주소를 설정으로 옮겼습니다. Docker 이미지에서 사용할 직접 의존성 버전은 `requirements-docker.txt`에 기록했습니다.

| 환경변수 | 기본값 | Compose에서 사용할 값 |
| --- | --- | --- |
| `CHATBOT_FRONTEND_HOST` | `127.0.0.1` | `0.0.0.0` |
| `CHATBOT_FRONTEND_PORT` | `8080` | `8080` |
| `CHATBOT_BACKEND` | `http://127.0.0.1:8000` | `http://backend:8000` |

## Windows PowerShell에서 확인

백엔드가 `127.0.0.1:8000`에서 동작 중이라면 아래 명령으로 프런트엔드를 실행합니다. 이전에 LAN 주소로 접속했다면 `CHATBOT_FRONTEND_HOST`에 이 PC에 할당된 주소를 지정할 수 있습니다.

```powershell
Set-Location 'D:\chat-bot-docker'
$env:CHATBOT_FRONTEND_HOST = '127.0.0.1'
$env:CHATBOT_FRONTEND_PORT = '8080'
$env:CHATBOT_BACKEND = 'http://127.0.0.1:8000'
.\.venv\Scripts\python.exe .\frontend\server.py
```

다른 PowerShell 창에서 프런트엔드 경유 응답을 확인합니다.

```powershell
Invoke-RestMethod 'http://127.0.0.1:8080/api/health'
```

## 검증 결과

- Windows Python에서 프런트엔드 모듈을 가져올 때 서버가 시작되지 않고, 스크립트로 실행할 때 기본 주소가 적용되는 것을 확인했습니다.
- 루프백에서 프런트엔드의 HTML 응답과 테스트 백엔드의 `/health` 응답을 전달하는 동작을 확인했습니다.
- Linux 이미지에서의 패키지 설치와 실제 Llama 응답은 Step 04~05에서 확인합니다.
