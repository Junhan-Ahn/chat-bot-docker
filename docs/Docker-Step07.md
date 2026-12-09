# Docker Step 07 — 기존 서비스와 GPU 1번 사용 검증

[Step 06](Docker-Step06.md)을 마친 Windows PowerShell에서 실행합니다. 새 창을 사용한다면 해당 문서의 SSH 접속 변수와 `Invoke-ChatbotServer` 함수를 먼저 준비합니다.

## 1. 기존 컨테이너 상태와 CPU·RAM 확인

```powershell
Invoke-ChatbotServer @'
docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
'@
```

```powershell
Invoke-ChatbotServer @'
ids="$(docker ps -q)"
test -n "$ids"
docker inspect --format '{{.Name}} status={{.State.Status}} restarts={{.RestartCount}} oom={{.State.OOMKilled}}' $ids
'@
```

```powershell
Invoke-ChatbotServer @'
docker stats --no-stream --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}'
'@
```

챗봇과 기존 서비스가 실행 중인지 보고, 요청을 보내기 전후로 재시작 횟수와 OOM 상태를 비교합니다. `docker stats`의 메모리는 호스트 RAM 사용량입니다.

## 2. GPU의 UUID, 메모리, 프로세스 PID 대조

```powershell
Invoke-ChatbotServer 'nvidia-smi --query-gpu=index,uuid,memory.used,memory.total,utilization.gpu --format=csv'
```

```powershell
Invoke-ChatbotServer 'nvidia-smi --query-compute-apps=gpu_uuid,pid,process_name,used_gpu_memory --format=csv'
```

```powershell
Invoke-ChatbotServer 'docker top chat-bot-docker-backend-1 -eo pid,args'
```

GPU 1번 UUID의 프로세스 PID가 백엔드의 Python PID와 일치하는지 확인합니다. 질문을 보내는 동안 GPU 1번을 연속으로 관찰하려면 아래 명령을 실행하고 `Ctrl+C`로 끝냅니다.

```powershell
Invoke-ChatbotServer 'nvidia-smi -i 1 -l 1' -Interactive
```

## 3. 직접 접속 주소에서 질문과 출처 확인

[Step 06](Docker-Step06.md)의 `$serverIp` 값을 사용합니다. 질문은 실제 사내 문서를 제공하도록 배포한 환경에서 실행합니다.

```powershell
$baseUrl = "http://${serverIp}:18080"
$health = Invoke-RestMethod "$baseUrl/api/health"
if (-not $health.model_loaded) { throw '백엔드 모델이 준비되지 않았습니다.' }
```

```powershell
$body = @{ question = '질병으로 장기간 출근할 수 없을 때 어떻게 해야 하나요?' } | ConvertTo-Json -Compress
$reply = Invoke-RestMethod "$baseUrl/api/chat" -Method Post -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($body)) -TimeoutSec 185
if (-not $reply.answer -or -not $reply.sources) { throw '답변 또는 출처가 비어 있습니다.' }
```

```powershell
$source = [Uri]::EscapeDataString($reply.sources[0].document)
$document = Invoke-RestMethod "$baseUrl/api/document?source=$source"
if (-not $document.sections) { throw '출처 문서 조항을 열지 못했습니다.' }
'CHAT_AND_DOCUMENT_OK'
```

## 2026-12-09 실행 기록

| 항목 | 확인 결과 |
| --- | --- |
| 포트 | 챗봇 프런트엔드는 서버 물리 IPv4의 `18080`, 백엔드는 서버 루프백의 `18000`에 연결됐습니다. 기존 서비스의 호스트 포트와 겹치지 않았습니다. |
| 컨테이너 상태 | 챗봇과 기존 추론·학습 서비스가 실행 중이었습니다. 검사한 다섯 컨테이너에서 `restarts=0`과 `oom=false`를 확인했습니다. |
| 호스트 RAM | 표본을 채취했을 때 프런트엔드 약 `22.65 MiB`, 챗봇 백엔드 약 `817 MiB`였습니다. |
| GPU 1번 | 백엔드 Python PID와 GPU 1번 계산 프로세스 PID가 일치했습니다. GPU 1번 전체 사용량은 `2,893 / 23,034 MiB`, 챗봇 Python 프로세스 사용량은 `2,884 MiB`였습니다. |
| GPU 0번 및 대기 상태 | 확인 시점의 GPU 0번 메모리 사용량은 `0 MiB`였고, GPU 1번의 대기 사용률은 `0%`였습니다. |
| 최종 사용자 확인 | Ubuntu에서 컨테이너 기동 및 새 포트의 상태 API를 확인했고, Windows 브라우저에서 서버 물리 IPv4로 직접 접속해 정상 동작을 확인했습니다. |

자원 수치는 확인 시점의 값입니다. 기존 모델이 추론하거나 학습하는 시간대에 같은 명령을 실행하면 동시 부하를 비교할 수 있습니다.
