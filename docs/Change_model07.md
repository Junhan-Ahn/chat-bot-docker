# 모델 교체 Step 07 — 기존 챗봇과 함께 Gemma 챗봇 테스트

[Step 06](Change_model06.md)의 새 디렉터리 `~/chat-bot-gemma-docker`에서 실행합니다. 새 프런트엔드와 백엔드는 처음에는 Ubuntu 내부에서 테스트합니다.

| 프로젝트 | 프런트엔드 | 백엔드 |
| --- | --- | --- |
| `chat-bot-docker` | 서버 물리 IPv4의 `18080` | `127.0.0.1:18000` |
| `chat-bot-gemma-docker` | `127.0.0.1:18081` | `127.0.0.1:18001` |

## 시작 전 GPU와 프로젝트 설정 확인

```powershell
ssh -p $sshPort $linuxServer 'nvidia-smi -i 1 --query-gpu=index,name,uuid,memory.used,memory.free --format=csv'
```

두 프로젝트의 생성 모델이 GPU 1번을 공유합니다. 새 GGUF는 약 7.12 GB이며, GPU 실행에는 KV 캐시와 작업 메모리도 필요합니다. 여유가 충분한 시점에 테스트합니다.

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-gemma-docker && docker compose -p chat-bot-gemma-docker -f compose.gemma.yaml -f compose.model.yaml config --images'
```

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-gemma-docker && CHATBOT_FRONTEND_BIND_IPV4=127.0.0.1 CHATBOT_UID=$(id -u) CHATBOT_GID=$(id -g) docker compose -p chat-bot-gemma-docker -f compose.gemma.yaml -f compose.model.yaml up -d --no-build --pull never --wait --wait-timeout 240'
```

```powershell
ssh -p $sshPort $linuxServer 'docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"'
```

```powershell
ssh -p $sshPort $linuxServer 'curl -fsS http://127.0.0.1:18081/api/health'
```

실패 시 새 프로젝트의 백엔드 로그를 확인합니다.

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-gemma-docker && docker compose -p chat-bot-gemma-docker -f compose.gemma.yaml -f compose.model.yaml logs --tail=100 backend'
```

## GPU·CPU와 검색 결과 확인

```powershell
ssh -p $sshPort $linuxServer 'docker top chat-bot-gemma-docker-backend-1 -eo pid,args'
```

```powershell
ssh -p $sshPort $linuxServer 'nvidia-smi -i 1 --query-compute-apps=gpu_uuid,pid,process_name,used_gpu_memory --format=csv'
```

```powershell
ssh -p $sshPort $linuxServer 'docker exec chat-bot-gemma-docker-backend-1 python -m app.hybrid_search 인턴'
```

```powershell
$cpuCheck = "from app import semantic_search as s; s.load_search_engine(); print(s._model.device)"
ssh -p $sshPort $linuxServer "docker exec chat-bot-gemma-docker-backend-1 python -c '$cpuCheck'"
```

호스트의 GPU 1번 프로세스 PID와 새 백엔드 PID가 일치하고, 임베딩의 장치 출력이 `cpu`인지 확인합니다.

## SSH를 통해 새 프런트엔드 API 확인

PowerShell에서 UTF-8 JSON을 만들어 Ubuntu 내부의 `18081`로 요청합니다. 공개 주소로 열기 전에 `인턴`, `인턴제도`, 일반 검색 질문과 문서에 없는 질문을 확인합니다.

```powershell
function Invoke-GemmaTestChat([string] $question) {
    $body = @{question = $question} | ConvertTo-Json -Compress
    $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($body))
    ssh -p $sshPort $linuxServer "printf '%s' '$encoded' | base64 -d | curl -fsS --max-time 180 -H 'Content-Type: application/json; charset=utf-8' --data-binary @- http://127.0.0.1:18081/api/chat"
}
```

```powershell
Invoke-GemmaTestChat '인턴'
```

```powershell
Invoke-GemmaTestChat '인턴제도'
```

```powershell
Invoke-GemmaTestChat '질병으로 장기간 출근할 수 없을 때 어떤 제도를 이용할 수 있나요?'
```

```powershell
Invoke-GemmaTestChat '화성 우주선 주차 규정'
```

답변과 출처가 일치하는지 확인합니다. 원본과 새 컨테이너가 함께 `healthy`이고 GPU 1번에 여유가 있으면 [Step 08](Change_model08.md)에서 새 프런트엔드를 서버 주소에 엽니다.
