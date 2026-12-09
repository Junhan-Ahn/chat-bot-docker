# Docker Step 04 — Ubuntu에서 이미지 불러오기 및 실행

[Step 03](Docker-Step03.md)의 전송과 체크섬 확인이 끝난 뒤, SSH에 접속한 Ubuntu 26 Linux 셸에서 실행합니다. 이미지에는 Linux AMD64용 실행 파일이 들어 있으므로 `uname -m`에서 `x86_64`가 표시되는지 확인합니다.

## 1. 서버에 이미지 불러오기

```bash
cd "$HOME/chat-bot-docker"
uname -m
docker compose version
docker image load --input chat-bot-gpu1-linux-amd64.tar
docker image inspect --format '{{.Os}}/{{.Architecture}} {{.Id}}' chat-bot-backend:gpu1 chat-bot-frontend:linux-amd64
```

## 2. 불러온 이미지에서 GPU 1번 확인

```bash
nvidia-smi -i 1 --query-gpu=index,name,pci.bus_id,uuid --format=csv
docker run --rm --pull=never --gpus 'device=1' chat-bot-backend:gpu1 nvidia-smi --query-gpu=name,pci.bus_id,uuid --format=csv
```

두 명령에서 동일한 GPU UUID가 나오는지 확인합니다. 전달 검사에서 문제가 나면 [GPU 1번 배포 기록](Docker-GPU1.md)을 참고하세요.

## 3. Compose로 기동

```bash
export COMPOSE_FILE=compose.yaml:compose.gpu.yaml
export CHATBOT_UID="$(id -u)"
export CHATBOT_GID="$(id -g)"
docker compose config --quiet
docker compose up -d --no-build --pull never --wait --wait-timeout 240
docker compose ps
```

`--no-build --pull never`는 `docker image load`로 받은 이미지를 사용합니다. 서비스가 `healthy`가 되면 [Step 05](Docker-Step05.md)에서 질문, 출처와 GPU 메모리 사용을 확인합니다. 기동 상태를 자세히 확인할 때는 아래 명령을 사용합니다.

```bash
docker compose ps -a
docker compose logs --tail=100 backend frontend
```

호스트 `8080`을 이미 사용 중이라면 `export CHATBOT_HTTP_PORT=8081`로 설정한 뒤 기동합니다. 새 SSH 창에서는 `COMPOSE_FILE`과 변경한 포트를 다시 설정합니다.
