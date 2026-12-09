# Docker Step 08 — 챗봇 중지 및 다시 시작

Ubuntu 서버의 `~/chat-bot-docker`에서 시작한 프런트엔드와 GPU 백엔드를 관리하는 절차입니다. [Step 06](Docker-Step06.md)에서 적용한 `compose.yaml`, `compose.gpu.yaml`, `compose.ports.yaml`을 함께 사용합니다.

| 서비스 | 호스트 접속 주소 | 역할 |
| --- | --- | --- |
| `frontend` | 서버 물리 IPv4의 `18080` | 브라우저 화면과 API 프록시 |
| `backend` | `127.0.0.1:18000` | FastAPI, 문서 검색, Llama 추론 |

## Ubuntu 서버에서 바로 실행

Ubuntu 서버 터미널에 접속한 상태에서는 컨테이너 이름을 지정해 챗봇 두 개를 제어합니다.

**중지**

```bash
docker stop chat-bot-docker-frontend-1 chat-bot-docker-backend-1
```

**다시 시작**

```bash
docker start chat-bot-docker-backend-1 chat-bot-docker-frontend-1
```

다시 시작한 뒤 `docker ps`에서 두 컨테이너가 `healthy`인지 확인합니다.

## 1. Windows PowerShell에서 SSH 정보 준비

Step 03에서 설정한 변수가 같은 창에 있으면 그대로 사용해도 됩니다.

```powershell
$linuxServer = Read-Host 'SSH 계정@서버'
$sshPort = Read-Host 'SSH 포트 (기본 22)'
if (-not $sshPort) { $sshPort = '22' }
```

현재 프로젝트에서 실행 중이거나 중지된 컨테이너를 확인합니다.

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && docker compose -f compose.yaml -f compose.gpu.yaml -f compose.ports.yaml ps -a'
```

## 2. 챗봇 중지

아래 명령은 이 Compose 프로젝트의 `frontend`와 `backend`만 중지합니다. 중지 중에는 챗봇 접속이 끊기고, 백엔드 추론 프로세스가 종료되면서 사용하던 GPU 메모리가 해제됩니다.

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && docker compose -f compose.yaml -f compose.gpu.yaml -f compose.ports.yaml stop frontend backend'
```

상태를 다시 확인합니다. `ps -a`에서 두 컨테이너가 `Exited`로 표시됩니다. 중지 후에도 같은 컨테이너를 다시 시작할 수 있습니다. [Docker Compose stop](https://docs.docker.com/reference/cli/docker/compose/stop/)

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && docker compose -f compose.yaml -f compose.gpu.yaml -f compose.ports.yaml ps -a'
```

## 3. 챗봇 다시 시작

중지된 두 컨테이너를 기존 GPU와 포트 설정으로 다시 시작합니다. `--wait`가 모델과 프런트엔드의 상태 검사를 기다립니다. [Docker Compose start](https://docs.docker.com/reference/cli/docker/compose/start/)

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && docker compose -f compose.yaml -f compose.gpu.yaml -f compose.ports.yaml start --wait --wait-timeout 240 backend frontend'
```

두 컨테이너가 `healthy`인지 확인하고 백엔드 상태 API를 호출합니다.

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && docker compose -f compose.yaml -f compose.gpu.yaml -f compose.ports.yaml ps'
ssh -p $sshPort $linuxServer 'curl -fsS http://127.0.0.1:18000/health'
```

Windows에서 [Step 06](Docker-Step06.md)의 물리 IPv4를 사용해 브라우저를 엽니다. `$serverIp` 변수가 없는 새 창이라면 서버 IPv4를 입력합니다.

```powershell
$serverIp = Read-Host 'Ubuntu 물리 IPv4'
Invoke-RestMethod "http://${serverIp}:18080/api/health"
Start-Process "http://${serverIp}:18080/"
```

## 컨테이너를 삭제했거나 배포 설정이 달라진 경우

저장된 이미지를 사용해 컨테이너를 다시 구성합니다. 이 경우 모델·문서 데이터 폴더와 세 Compose 파일이 서버에 있어야 합니다.

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && CHATBOT_HTTP_PORT=18080 CHATBOT_UID="$(id -u)" CHATBOT_GID="$(id -g)" docker compose -f compose.yaml -f compose.gpu.yaml -f compose.ports.yaml up -d --no-build --pull never --wait --wait-timeout 240'
```
