# Docker Step 05 — PowerShell에서 GPU 1번, 질문, 출처 검증

[Step 04](Docker-Step04.md)에서 두 서비스가 `healthy`로 표시된 다음 PowerShell에서 검증합니다.

## 1. GPU UUID와 백엔드 프로세스 확인

```powershell
$hostGpu = ssh -p $sshPort $linuxServer 'nvidia-smi -i 1 --query-gpu=uuid --format=csv,noheader'
if ($LASTEXITCODE -ne 0) { throw '서버 GPU 1번 UUID 조회 실패' }

$backendGpu = ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && docker compose -f compose.yaml -f compose.gpu.yaml exec -T backend nvidia-smi --query-gpu=uuid --format=csv,noheader'
if ($LASTEXITCODE -ne 0 -or -not $hostGpu -or $hostGpu -cne $backendGpu) { throw '백엔드 GPU UUID가 호스트 GPU 1번과 일치하지 않음' }
'GPU1_UUID_OK'

ssh -p $sshPort $linuxServer 'nvidia-smi -i 1 --query-compute-apps=pid,process_name,used_gpu_memory --format=csv'
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && docker compose -f compose.yaml -f compose.gpu.yaml top backend'
```

GPU 프로세스 목록의 PID와 백엔드 Python PID를 대조해 GPU 메모리 사용을 확인합니다.

## 2. 별도 PowerShell 창에서 SSH 터널 열기

```powershell
$linuxServer = Read-Host 'SSH 계정@서버'
$sshPort = Read-Host 'SSH 포트 (기본 22)'
if (-not $sshPort) { $sshPort = '22' }
ssh -p $sshPort -N -o ExitOnForwardFailure=yes -L 8080:127.0.0.1:8080 $linuxServer
```

서버 포트를 `8081`로 바꿨다면 포워딩 문자열의 마지막 포트를 `8081`로 지정합니다. Windows에서 `8080`을 쓰고 있다면 첫 포트를 `18080`으로 바꾸고 다음 검사의 `$baseUrl`을 업데이트합니다.

## 3. 원래 PowerShell 창에서 응답·출처 검증

```powershell
$baseUrl = 'http://127.0.0.1:8080'
$health = Invoke-RestMethod "$baseUrl/api/health"
if (-not $health.model_loaded) { throw '백엔드 모델 준비 상태를 확인하지 못함' }

$body = @{ question = '질병으로 장기간 출근할 수 없을 때' } | ConvertTo-Json -Compress
$reply = Invoke-RestMethod "$baseUrl/api/chat" -Method Post -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($body)) -TimeoutSec 185
if (-not $reply.answer -or -not $reply.sources) { throw '응답 또는 출처가 비어 있음' }

$source = $reply.sources[0].document
$query = [Uri]::EscapeDataString($source)
$document = Invoke-RestMethod "$baseUrl/api/document?source=$query"
if ($document.document -cne $source -or -not $document.sections) { throw '출처 문서의 조항을 열 수 없음' }
'CHAT_AND_DOCUMENT_OK'

Start-Process $baseUrl
```

브라우저에서 질문과 출처 링크를 확인합니다. 서버에서 나온 `GPU1_UUID_OK`와 `CHAT_AND_DOCUMENT_OK` 결과를 배포 기록에 남깁니다.
