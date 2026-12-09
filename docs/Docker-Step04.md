# Docker Step 04 — PowerShell에서 Ubuntu 이미지 로드 및 기동

[Step 03](Docker-Step03.md)의 전송을 마친 PowerShell 창에서 실행합니다. 새 창이라면 Step 03의 `$linuxServer`와 `$sshPort`부터 설정합니다. 명령은 SSH를 통해 Ubuntu 서버에서 실행됩니다.

## 1. 서버 확인과 이미지 로드

```powershell
ssh -p $sshPort $linuxServer 'uname -m && docker compose version'
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && docker image load --input chat-bot-gpu1-linux-amd64.tar'
if ($LASTEXITCODE -ne 0) { throw '서버 이미지 로드 실패' }

ssh -p $sshPort $linuxServer "docker image inspect --format '{{.Os}}/{{.Architecture}} {{.Id}}' chat-bot-backend:gpu1 chat-bot-frontend:linux-amd64"
```

Ubuntu는 `x86_64`, 두 이미지는 `linux/amd64`로 표시되어야 합니다.

## 2. 실제 서버 GPU 1번과 이미지에 전달된 GPU 확인

```powershell
ssh -p $sshPort $linuxServer 'nvidia-smi -i 1 --query-gpu=index,name,pci.bus_id,uuid --format=csv'
ssh -p $sshPort $linuxServer 'docker run --rm --pull=never --gpus device=1 chat-bot-backend:gpu1 nvidia-smi --query-gpu=name,pci.bus_id,uuid --format=csv'
if ($LASTEXITCODE -ne 0) { throw 'Docker 컨테이너에 GPU 1번 연결 실패' }
```

두 명령의 GPU UUID가 같은지 확인합니다.

## 3. 불러온 이미지로 기동

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && docker compose -f compose.yaml -f compose.gpu.yaml config --quiet'
if ($LASTEXITCODE -ne 0) { throw '서버 Compose 설정 오류' }

ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && CHATBOT_UID=$(id -u) CHATBOT_GID=$(id -g) docker compose -f compose.yaml -f compose.gpu.yaml up -d --no-build --pull never --wait --wait-timeout 240'
if ($LASTEXITCODE -ne 0) { throw '챗봇 기동 또는 상태 검사 실패' }

ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && docker compose -f compose.yaml -f compose.gpu.yaml ps'
```

`--no-build --pull never`로 서버가 `docker image load`로 받은 이미지를 실행합니다. 두 서비스가 `healthy`가 되면 [Step 05](Docker-Step05.md)로 진행합니다.

기동이 실패하면 로그를 확인합니다.

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && docker compose -f compose.yaml -f compose.gpu.yaml ps -a'
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && docker compose -f compose.yaml -f compose.gpu.yaml logs --tail=100 backend frontend'
```

서버 `8080` 포트가 사용 중이라면 기동 명령의 `CHATBOT_UID` 앞에 `CHATBOT_HTTP_PORT=8081`을 추가하고, Step 05의 SSH 터널이 연결할 서버 포트를 `8081`로 지정합니다.


## 2026-12-09 실행 기록

- `docker image load`에서 `chat-bot-backend:gpu1`과 `chat-bot-frontend:linux-amd64`가 로드됐습니다. 두 이미지 모두 `linux/amd64`로 확인했습니다.
- 호스트 GPU 1번과 CUDA 12.8.1 컨테이너에서 확인한 NVIDIA L4의 PCI 주소 및 GPU UUID가 일치했습니다.
- 최초 기동 시 두 컨테이너 모두 `Healthy`였습니다. 최초 프런트엔드 호스트 주소는 `127.0.0.1:8080`이었습니다. 최종 주소와 포트는 [Step 06](Docker-Step06.md)에서 적용합니다.
