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

## Ubuntu 실행 및 GPU 확인 결과

- 새 프런트엔드 `127.0.0.1:18081`과 백엔드 `127.0.0.1:18001`이 모두 `healthy`였습니다. 새 프런트엔드의 `/api/health`는 `model_loaded: true`를 반환했습니다.
- 기존 프런트엔드와 백엔드도 함께 `healthy`였습니다.
- 실행 직전 L4 GPU 1번의 여유 메모리는 19,652 MiB였습니다. 실행 후 `docker top`으로 두 백엔드의 PID를 확인하고, 같은 GPU UUID에서 아래 메모리 사용을 확인했습니다.

| 생성 모델 | GPU | 생성 프로세스 사용 메모리 |
| --- | --- | ---: |
| 기존 Llama | L4 GPU 1번 | 2,904 MiB |
| 새 Gemma 4 | L4 GPU 1번 | 8,956 MiB |
| 합계 | L4 GPU 1번 | 11,860 MiB |

임베딩 인덱스 생성과 질의 검색은 CPU FP32로 설정했습니다. 배포한 이미지의 CPU용 PyTorch 확인은 [Step 05](Change_model05.md#빌드-및-저장-결과), 공개 주소의 실제 질문 검증은 [Step 08](Change_model08.md#최종-운영-확인-결과)에 기록했습니다.
