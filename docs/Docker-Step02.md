# Docker Step 02 — 이미지와 Compose 구성

하나의 `Dockerfile`에서 CPU 백엔드와 Python 정적 프런트엔드 이미지를 만듭니다. Linux에서는 `compose.yaml`로 두 서비스를 함께 실행합니다.

| 서비스 | 동작 |
| --- | --- |
| `backend` | 컨테이너 내부 `8000` 포트에서 FastAPI, Llama, FAISS를 실행합니다. |
| `frontend` | `CHATBOT_BACKEND=http://backend:8000`으로 API 요청을 전달합니다. Linux 호스트의 `127.0.0.1:8080`으로 연결합니다. |

백엔드 이미지는 Python 3.11을 사용하며 PyTorch는 CPU wheel을 설치합니다. `llama-cpp-python`은 빌드 단계에서 Linux용으로 컴파일합니다. `.dockerignore`는 이미지 빌드에 필요한 소스와 프런트엔드 자산만 허용합니다. Compose가 런타임에 `models`, `data/processed`, `data/index`를 백엔드에 읽기 전용으로 연결합니다.

Linux 서버에 소스와 데이터를 올린 다음 프로젝트 폴더에서 아래 명령으로 Compose 구성을 검사할 수 있습니다. 실제 빌드와 기동은 [Step 04](Docker-Step04.md)에서 실행합니다.

```bash
cd "$HOME/chat-bot-docker"
docker compose config --quiet
```

## 검증 결과

Windows에서 YAML을 읽어 Dockerfile 빌드 대상, 서비스 주소, 상태 검사 명령, 데이터 마운트 경로를 대조했습니다. 검색 패키지의 버전이 기존 Windows 환경과 일치하며 Linux x86-64용 PyTorch CPU wheel이 배포되는 것도 확인했습니다. Linux에서의 이미지 빌드와 Compose 실행은 서버 단계에서 확인합니다.
