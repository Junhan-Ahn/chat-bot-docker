# Docker Step 04 — Linux에서 이미지 빌드 및 기동

[Step 03](Docker-Step03.md)의 파일 확인까지 마친 뒤, SSH에 접속한 Linux 셸에서 순서대로 실행합니다. 이 절차는 Docker Engine과 Compose 플러그인이 설치된 x86-64 CPU 서버를 기준으로 합니다.

## 1. Docker와 서버 환경 확인

```bash
cd "$HOME/chat-bot-docker"
uname -m
docker compose version
docker info --format '{{.ServerVersion}}'
df -h .
```

`uname -m`에서 `x86_64`가 나오고 Docker 서버 버전이 표시되는지 확인합니다. Docker 접근이 거부되면 해당 서버에서 Docker를 실행할 수 있는 계정으로 진행합니다.

## 2. Compose 구성과 이미지 빌드

백엔드 컨테이너는 파일을 전송한 계정의 UID와 GID로 실행하여 읽기 전용 모델 및 데이터 파일에 접근합니다. 빌드는 PyTorch CPU 패키지 다운로드와 `llama-cpp-python` 컴파일 때문에 첫 실행에 시간이 걸릴 수 있습니다.

```bash
export CHATBOT_UID="$(id -u)"
export CHATBOT_GID="$(id -g)"
docker compose config --quiet
docker compose build
```

## 3. 서비스 기동 및 상태 확인

```bash
docker compose up -d --wait --wait-timeout 240
docker compose ps
```

두 서비스가 `healthy`가 되면 [Step 05](Docker-Step05.md)로 진행합니다. 기동이 실패하면 아래 명령으로 원인을 확인합니다.

```bash
docker compose ps -a
docker compose logs --tail=100 backend frontend
```

Linux 호스트에서 `8080` 포트를 이미 사용하면 `export CHATBOT_HTTP_PORT=8081` 후 기동 명령을 다시 실행합니다. 이때 Step 05의 호스트 접속 포트도 `8081`을 사용합니다.

서버 빌드 결과는 Linux에서 위 명령을 실행한 뒤 기록합니다.
