# 모델 교체 Step 08 — Gemma 프런트엔드 공개와 동시 운영 확인

[Step 07](Change_model07.md)까지 검증한 뒤 새 프런트엔드를 Ubuntu 물리 IPv4의 `18081`에 바인딩합니다. 기존 챗봇은 `18080`, 새 챗봇은 `18081`을 사용합니다.

Windows PowerShell에서 Ubuntu 서버에 SSH로 접속합니다. Step 07의 SSH 연결이 열려 있으면 같은 Linux 셸에서 이어서 실행합니다.

```powershell
ssh -p $sshPort $linuxServer
```

## 새 프런트엔드 접속 주소 설정

```bash
cd ~/chat-bot-gemma-docker
```

```bash
ip -br -4 addr show scope global
```

위에서 확인한 Ubuntu의 물리 IPv4를 입력하면, 새 프로젝트 폴더의 `.env`에 바인딩 주소가 저장됩니다.

```bash
read -r -p 'Ubuntu 서버의 물리 IPv4: ' server_ip
if ip -o -4 addr show scope global | awk -v address="$server_ip" '{ split($4, ip, "/"); if (ip[1] == address) found=1 } END { exit !found }'; then
    printf 'CHATBOT_FRONTEND_BIND_IPV4=%s\n' "$server_ip" > .env
else
    printf '%s\n' '이 서버에 설정된 IPv4 주소를 입력하세요.' >&2
fi
```

```bash
docker compose -p chat-bot-gemma-docker -f compose.gemma.yaml -f compose.model.yaml up -d --no-deps --no-build --pull never --wait --wait-timeout 120 frontend
```

## 두 챗봇의 접속 및 GPU 확인

```bash
curl -fsS "http://$server_ip:18080/api/health"
```

```bash
curl -fsS "http://$server_ip:18081/api/health"
```

```bash
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
```

브라우저에서 `http://서버주소:18081`을 열고 `인턴`과 `인턴제도`의 답변과 문서 출처를 확인합니다. 새 백엔드는 Ubuntu 내부 주소 `127.0.0.1:18001`에서 확인할 수 있습니다.

```bash
docker top chat-bot-gemma-docker-backend-1 -eo pid,args
```

```bash
nvidia-smi -i 1 --query-compute-apps=gpu_uuid,pid,process_name,used_gpu_memory --format=csv
```

## 새 챗봇만 중지 또는 재시작

### 기존 컨테이너 직접 중지·시작

Ubuntu 서버의 Linux 셸에서 아래 명령을 실행합니다. 두 명령은 `chat-bot-gemma-docker`의 프런트엔드와 백엔드를 대상으로 합니다.

**중지**

```bash
docker stop chat-bot-gemma-docker-frontend-1 chat-bot-gemma-docker-backend-1
```

**다시 시작**

```bash
docker start chat-bot-gemma-docker-backend-1 chat-bot-gemma-docker-frontend-1
```

```bash
docker ps --filter 'name=chat-bot-gemma-docker' --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
```

두 컨테이너가 `healthy`이면 브라우저에서 서버 주소의 `18081`을 엽니다.

### Compose로 중지·재시작

Compose 파일을 사용해 시작과 상태 확인까지 한 번에 진행하려면 `~/chat-bot-gemma-docker`에서 실행합니다.

```bash
docker compose -p chat-bot-gemma-docker -f compose.gemma.yaml -f compose.model.yaml stop
```

```bash
CHATBOT_UID="$(id -u)" CHATBOT_GID="$(id -g)" docker compose -p chat-bot-gemma-docker -f compose.gemma.yaml -f compose.model.yaml up -d --no-build --pull never --wait --wait-timeout 240
```

문제가 발생하면 새 프로젝트를 중지하고 기존 `18080` 주소를 사용합니다. 운영 기록에는 응답과 출처 확인 결과, 새 프런트엔드 주소, GPU 1번 사용량을 남깁니다.

## 최종 운영 확인 결과

| 프로젝트 | 브라우저 접속 포트 | 서버 내부 백엔드 포트 | 상태 확인 |
| --- | --- | --- | --- |
| 기존 `chat-bot-docker` | 서버 물리 IPv4의 `18080` | `127.0.0.1:18000` | `status: ok`, `model_loaded: true` |
| 새 `chat-bot-gemma-docker` | 서버 물리 IPv4의 `18081` | `127.0.0.1:18001` | `status: ok`, `model_loaded: true` |

Windows에서 두 공개 포트의 `/api/health`를 호출해 위 상태를 확인했습니다. 새 프런트엔드의 `/`는 HTTP 200을 반환했습니다. 새 프런트엔드의 `/api/chat`으로 다음 결과를 확인했습니다.

| 확인 질문 | 결과 |
| --- | --- |
| 인턴제도 | 답변과 출처 3개 반환. 첫 출처는 제10조이며, 이 확인 요청에는 약 5.7초 소요 |
| 화성 우주선 주차 규정 | 관련 문서가 없다는 답변과 출처 0개 반환 |

두 백엔드가 L4 GPU 1번을 공유하며, 모델 로딩 직후의 사용량은 [Step 07](Change_model07.md#ubuntu-실행-및-gpu-확인-결과)에 기록했습니다. 검색 기준 `0.72`의 오탐 한계는 [Step 04](Change_model04.md#실행-결과)에 기록했습니다.
