# Docker Step 05 — PowerShell에서 GPU 1번, 질문, 출처 검증

[Step 04](Docker-Step04.md)에서 두 서비스가 `healthy`로 표시된 다음 PowerShell에서 검증합니다. 아래 SSH 터널은 프런트엔드가 서버의 루프백에서 수신할 때 사용한 초기 접속 방법입니다. 운영 시의 물리 IPv4 직접 접속은 [Step 06](Docker-Step06.md)에 있습니다.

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
Get-NetTCPConnection -LocalPort 18080 -State Listen -ErrorAction SilentlyContinue
ssh -p $sshPort -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18080:127.0.0.1:8080 $linuxServer
```

첫 번째 명령의 출력이 없으면 Windows 포트 `18080`을 사용할 수 있습니다. [Step 06](Docker-Step06.md)에서 서버의 프런트엔드 포트를 `18080`으로 변경한 뒤에도 터널을 쓸 경우, 포워딩 문자열의 마지막 포트도 `18080`으로 지정합니다.

## 3. 원래 PowerShell 창에서 응답·출처 검증

```powershell
$baseUrl = 'http://127.0.0.1:18080'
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


## 2026-12-09 실행 기록

초기 서버 상태를 확인한 뒤, 실제 운영에서는 프런트엔드와 백엔드의 호스트 포트를 분리하고 물리 IPv4로 직접 접속하도록 전환했습니다. 최종 상태와 기존 컨테이너, GPU 프로세스의 확인 결과는 [Step 07](Docker-Step07.md)에 기록했습니다.
