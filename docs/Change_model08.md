# 모델 교체 Step 08 — Gemma 프런트엔드 공개와 동시 운영 확인

[Step 07](Change_model07.md)까지 검증한 뒤 새 프로젝트의 프런트엔드를 Ubuntu 물리 IPv4의 `18081`에 바인딩합니다. 기존 챗봇은 서버의 `18080`, 새 챗봇은 `18081`을 사용합니다.

## 새 프런트엔드 접속 주소 설정

```powershell
ssh -p $sshPort $linuxServer 'ip -br -4 addr show scope global'
```

Ubuntu의 실제 물리 IPv4를 입력합니다. 새 프로젝트 폴더의 `.env` 파일에 공개 바인딩을 저장합니다.

```powershell
$serverIp = Read-Host 'Ubuntu 서버의 물리 IPv4'
if ($serverIp -notmatch '^(?:\d{1,3}\.){3}\d{1,3}$') { throw 'IPv4 주소를 확인하세요.' }
$gemmaEnv = Join-Path $deploy 'gemma-server.env'
[IO.File]::WriteAllText($gemmaEnv, "CHATBOT_FRONTEND_BIND_IPV4=$serverIp" + [char]10, [Text.Encoding]::ASCII)
```

```powershell
scp -P $sshPort $gemmaEnv "${linuxServer}:chat-bot-gemma-docker/.env"
```

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-gemma-docker && docker compose -p chat-bot-gemma-docker -f compose.gemma.yaml -f compose.model.yaml up -d --no-deps --no-build --pull never --wait --wait-timeout 120 frontend'
```

## 두 챗봇의 접속 및 GPU 확인

```powershell
Invoke-RestMethod "http://${serverIp}:18080/api/health"
```

```powershell
Invoke-RestMethod "http://${serverIp}:18081/api/health"
```

```powershell
ssh -p $sshPort $linuxServer 'docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"'
```

브라우저에서 `http://서버주소:18081`에 접속해 `인턴`과 `인턴제도`의 답변과 문서 출처 열기를 확인합니다. 백엔드 직접 확인은 Ubuntu의 `127.0.0.1:18001`에서 가능합니다.

```powershell
ssh -p $sshPort $linuxServer 'docker top chat-bot-gemma-docker-backend-1 -eo pid,args'
```

```powershell
ssh -p $sshPort $linuxServer 'nvidia-smi -i 1 --query-compute-apps=gpu_uuid,pid,process_name,used_gpu_memory --format=csv'
```

## 새 챗봇만 중지 또는 재시작

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-gemma-docker && docker compose -p chat-bot-gemma-docker -f compose.gemma.yaml -f compose.model.yaml stop'
```

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-gemma-docker && CHATBOT_UID=$(id -u) CHATBOT_GID=$(id -g) docker compose -p chat-bot-gemma-docker -f compose.gemma.yaml -f compose.model.yaml up -d --no-build --pull never --wait --wait-timeout 240'
```

문제가 발생하면 새 프로젝트만 중지한 뒤 기존 `18080` 주소를 사용합니다. 검증한 질문과 응답 시간, 새 프런트엔드 주소, GPU 1번 사용량을 운영 기록에 추가합니다.
