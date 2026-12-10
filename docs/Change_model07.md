# 모델 교체 Step 07 — 기존 챗봇과 함께 Gemma 챗봇 테스트

[Step 06](Change_model06.md)의 이미지와 파일을 사용합니다. 먼저 Windows PowerShell에서 Ubuntu 서버에 SSH로 접속합니다. 아래의 Bash 명령은 접속한 Linux 셸에서 실행합니다.

```powershell
ssh -p $sshPort $linuxServer
```

| 프로젝트 | 프런트엔드 | 백엔드 |
| --- | --- | --- |
| `chat-bot-docker` | 서버 물리 IPv4의 `18080` | `127.0.0.1:18000` |
| `chat-bot-gemma-docker` | `127.0.0.1:18081` | `127.0.0.1:18001` |

## 시작 전 GPU와 프로젝트 설정 확인

```bash
cd ~/chat-bot-gemma-docker
```

```bash
nvidia-smi -i 1 --query-gpu=index,name,uuid,memory.used,memory.free --format=csv
```

두 프로젝트의 생성 모델이 물리 GPU 1번을 공유합니다. 새 모델 가중치와 KV 캐시, 작업 메모리를 올릴 여유가 있는지 확인합니다.

```bash
docker compose -p chat-bot-gemma-docker -f compose.gemma.yaml -f compose.model.yaml config --images
```

## 새 프로젝트 시작

```bash
CHATBOT_FRONTEND_BIND_IPV4=127.0.0.1 CHATBOT_UID="$(id -u)" CHATBOT_GID="$(id -g)" docker compose -p chat-bot-gemma-docker -f compose.gemma.yaml -f compose.model.yaml up -d --no-build --pull never --wait --wait-timeout 240
```

```bash
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
```

```bash
curl -fsS http://127.0.0.1:18081/api/health
```

시작에 실패하면 새 프로젝트의 백엔드 로그를 확인합니다.

```bash
docker compose -p chat-bot-gemma-docker -f compose.gemma.yaml -f compose.model.yaml logs --tail=100 backend
```

## GPU와 임베딩 장치 확인

```bash
docker top chat-bot-gemma-docker-backend-1 -eo pid,args
```

```bash
nvidia-smi -i 1 --query-compute-apps=gpu_uuid,pid,process_name,used_gpu_memory --format=csv
```

```bash
docker exec chat-bot-gemma-docker-backend-1 python -c 'from app import semantic_search as s; s.load_search_engine(); print(s._model.device)'
```

GPU 1번 프로세스의 PID가 새 백엔드의 PID와 일치하고, 임베딩 장치가 `cpu`인지 확인합니다.

## 새 프런트엔드 API 확인

```bash
curl -fsS --max-time 180 -H 'Content-Type: application/json; charset=utf-8' --data-binary '{"question":"인턴"}' http://127.0.0.1:18081/api/chat
```

```bash
curl -fsS --max-time 180 -H 'Content-Type: application/json; charset=utf-8' --data-binary '{"question":"인턴제도"}' http://127.0.0.1:18081/api/chat
```

```bash
curl -fsS --max-time 180 -H 'Content-Type: application/json; charset=utf-8' --data-binary '{"question":"질병으로 장기간 출근할 수 없을 때 어떤 제도를 이용할 수 있나요?"}' http://127.0.0.1:18081/api/chat
```

```bash
curl -fsS --max-time 180 -H 'Content-Type: application/json; charset=utf-8' --data-binary '{"question":"화성 우주선 주차 규정"}' http://127.0.0.1:18081/api/chat
```

답변과 문서 출처를 대조합니다. 새 챗봇과 기존 챗봇이 함께 `healthy`이고 GPU 1번에 여유가 있으면 [Step 08](Change_model08.md)에서 새 프런트엔드를 서버 주소에 엽니다.
