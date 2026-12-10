# 모델 교체 Step 07 — Ubuntu에서 새 모델 테스트

[Step 06](Change_model06.md)에서 이미지를 로드한 뒤 Windows PowerShell에서 진행합니다. 별도 Compose 프로젝트 `chat-bot-model-test`가 Ubuntu의 `127.0.0.1:18081`에서 새 백엔드를 실행합니다. 기존 프런트엔드는 계속 `18080`을 사용합니다.

## 테스트 백엔드 시작

```powershell
ssh -p $sshPort $linuxServer "ss -H -ltn 'sport = :18081'"
```

```powershell
ssh -p $sshPort $linuxServer 'nvidia-smi -i 1 --query-gpu=index,name,uuid,memory.free --format=csv'
```

포트 조회에 출력이 없고 GPU 1번에 충분한 여유 메모리가 있으면 진행합니다. 7.12 GB GGUF 외에도 GPU 작업용 메모리와 KV 캐시가 필요합니다. GPU 메모리가 부족하면 여유가 생긴 뒤 시작합니다.

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && docker compose -p chat-bot-model-test -f compose.model-test.yaml -f compose.model.yaml config --images'
```

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && CHATBOT_UID=$(id -u) CHATBOT_GID=$(id -g) docker compose -p chat-bot-model-test -f compose.model-test.yaml -f compose.model.yaml up -d --no-build --pull never --wait --wait-timeout 240 backend'
```

```powershell
ssh -p $sshPort $linuxServer 'curl -fsS http://127.0.0.1:18081/health'
```

`model_loaded`가 `true`인지 확인합니다. 구동에 실패하면 오류를 확인하고 테스트 컨테이너만 중지할 수 있습니다.

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && docker compose -p chat-bot-model-test -f compose.model-test.yaml -f compose.model.yaml logs --tail=100 backend'
```

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && docker compose -p chat-bot-model-test -f compose.model-test.yaml -f compose.model.yaml stop backend'
```

## CPU 임베딩과 L4 GPU 1번 확인

정상 구동 시 다음 명령을 실행합니다. 첫 명령은 테스트 컨테이너에서 보이는 GPU UUID를 출력합니다. 둘째 명령의 호스트 PID를 셋째 명령의 GPU 1번 Python 프로세스와 대조합니다.

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && docker compose -p chat-bot-model-test -f compose.model-test.yaml -f compose.model.yaml exec -T backend nvidia-smi --query-gpu=uuid,name --format=csv'
```

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && docker compose -p chat-bot-model-test -f compose.model-test.yaml -f compose.model.yaml top backend'
```

```powershell
ssh -p $sshPort $linuxServer 'nvidia-smi -i 1 --query-compute-apps=gpu_uuid,pid,process_name,used_gpu_memory --format=csv'
```

테스트 컨테이너에서 임베딩 모델을 별도로 로드해 장치를 확인합니다. `cpu`가 출력되어야 합니다.

```powershell
$cpuCheck = "from app import semantic_search as s; s.load_search_engine(); print(s._model.device)"
ssh -p $sshPort $linuxServer "cd ~/chat-bot-docker && docker compose -p chat-bot-model-test -f compose.model-test.yaml -f compose.model.yaml exec -T backend python -c '$cpuCheck'"
```

## 질문, 응답 시간, 출처 확인

새 Windows PowerShell 창에서 아래 명령으로 테스트 포트만 연결하고 창을 열어 둡니다. 운영 주소 `18080`은 기존 방식으로 브라우저에서 계속 열 수 있습니다.

```powershell
$linuxServer = Read-Host 'SSH 계정@서버'
$sshPort = Read-Host 'SSH 포트 (기본 22)'
if (-not $sshPort) { $sshPort = '22' }
ssh -N -p $sshPort -o ExitOnForwardFailure=yes -L 127.0.0.1:18081:127.0.0.1:18081 $linuxServer
```

기존 PowerShell 창에서 다음 함수를 설정합니다. 같은 질문을 여러 번 실행하면 최초 임베딩 로딩이 포함된 응답 시간과 이후 응답 시간을 비교할 수 있습니다.

```powershell
function Invoke-ModelTestChat([string] $question) {
    $body = [Text.Encoding]::UTF8.GetBytes((@{question = $question} | ConvertTo-Json -Compress))
    $time = [Diagnostics.Stopwatch]::StartNew()
    $response = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:18081/chat' -ContentType 'application/json; charset=utf-8' -Body $body -TimeoutSec 180
    $time.Stop()
    [pscustomobject]@{ seconds = [Math]::Round($time.Elapsed.TotalSeconds, 2); answer = $response.answer; sources = $response.sources }
}
```

```powershell
Invoke-ModelTestChat '인턴'
```

```powershell
$result = Invoke-ModelTestChat '인턴제도'
$result | Format-List
```

```powershell
Invoke-ModelTestChat '질병으로 장기간 출근할 수 없을 때 어떤 제도를 이용할 수 있나요?'
```

```powershell
Invoke-ModelTestChat '화성 우주선 주차 규정'
```

```powershell
if ($result.sources.Count -gt 0) {
    $source = [Uri]::EscapeDataString($result.sources[0].document)
    Invoke-RestMethod "http://127.0.0.1:18081/document?source=$source" | Select-Object document
}
```

검색 결과가 한 건이면 앱은 해당 조항을 직접 반환합니다. 주제별 고정 응답 경로도 있습니다. 생성 품질을 비교할 때는 일반 검색으로 서로 다른 근거가 두 건 이상 반환되는 질문을 사용합니다. `인턴`과 `인턴제도`의 관련 출처, 답변과 원문 일치 여부, 모르는 질문 처리, GPU 배정과 메모리를 확인하고 [Step 08](Change_model08.md)로 이동합니다.
