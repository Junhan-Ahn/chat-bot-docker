# Docker Step 01 — Linux 실행 설정 준비

Windows에서 동작하는 `D:\chat-bot-docker`의 소스코드를 Linux CPU 컨테이너에서도 실행할 수 있도록 프런트엔드 수신 주소를 설정으로 옮겼습니다. Docker 이미지에서 사용할 직접 의존성 버전은 `requirements-docker.txt`에 기록했습니다.

| 환경변수 | 기본값 | Compose에서 사용할 값 |
| --- | --- | --- |
| `CHATBOT_FRONTEND_HOST` | `127.0.0.1` | `0.0.0.0` |
| `CHATBOT_FRONTEND_PORT` | `8080` | `8080` |
| `CHATBOT_BACKEND` | `http://127.0.0.1:8000` | `http://backend:8000` |

## 전체 작업 순서

| 단계 | 작업 |
| --- | --- |
| [Step 00](Step00_installation.md) | Windows 체크아웃, 모델·문서 데이터 복사, 패키지 설치와 로컬 실행 |
| Step 01 | 프런트엔드 수신 주소와 백엔드 주소의 환경변수 설정, 이미지 의존성 분리 |
| [Step 02](Docker-Step02.md) | WSL 2와 Docker Desktop 준비, Linux 이미지 빌드와 tar 저장 |
| [Step 03](Docker-Step03.md) | 이미지·Compose 파일·모델·검색 데이터 전송과 체크섬 확인 |
| [Step 04](Docker-Step04.md) | Ubuntu에서 이미지 로드, GPU 1번 장치 연결 확인, 초기 기동 |
| [Step 05](Docker-Step05.md) | 모델 상태와 질문·출처 확인. 초기 SSH 터널 접속 절차 포함 |
| [Step 06](Docker-Step06.md) | 기존 포트를 피하고 서버 물리 IPv4에서 브라우저 직접 접속 |
| [Step 07](Docker-Step07.md) | 기존 Docker 서비스와의 공존, GPU 메모리와 백엔드 PID 검증 |
| [Step 08](Docker-Step08.md) | 챗봇 중지, 다시 시작, 상태 확인 |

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


## 2026-12-09 실행 기록

프런트엔드의 HTML 응답과 상태 API 프록시가 Windows 런타임에서 동작하는 것을 확인했습니다. Docker GPU 이미지의 추가 변경은 [GPU 1번 배포 변경 기록](Docker-GPU1.md)에 있습니다.
