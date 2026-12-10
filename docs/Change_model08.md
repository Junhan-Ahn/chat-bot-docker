# 모델 교체 Step 08 — 운영 전환 및 이전 모델 복구

[Step 07](Change_model07.md)에서 검색, 답변, 출처와 GPU 1번 사용을 확인한 뒤 진행합니다. 기존 Compose 프로젝트에 모델 설정 파일을 추가하고 백엔드만 재생성합니다. 이 동안 기존 프런트엔드의 API 요청은 잠시 실패할 수 있습니다.

## 테스트 종료 후 운영 백엔드 전환

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && docker compose -p chat-bot-model-test -f compose.model-test.yaml -f compose.model.yaml stop backend'
```

```powershell
ssh -p $sshPort $linuxServer "docker image inspect --format '{{.RepoTags}}' chat-bot-backend:gpu1"
```

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && CHATBOT_HTTP_PORT=18080 docker compose -p chat-bot-docker -f compose.yaml -f compose.gpu.yaml -f compose.ports.yaml -f compose.model.yaml config --images'
```

`chat-bot-backend:gemma4-12b-eg2-v1`과 `chat-bot-frontend:linux-amd64`를 확인한 다음 실행합니다. 서버의 기존 포트 파일과 프런트엔드 바인딩을 이어서 사용합니다.

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && CHATBOT_HTTP_PORT=18080 CHATBOT_UID=$(id -u) CHATBOT_GID=$(id -g) docker compose -p chat-bot-docker -f compose.yaml -f compose.gpu.yaml -f compose.ports.yaml -f compose.model.yaml up -d --no-deps --no-build --pull never --wait --wait-timeout 240 backend'
```

```powershell
ssh -p $sshPort $linuxServer 'docker ps'
```

```powershell
$serverIp = Read-Host 'Ubuntu 서버의 물리 IPv4'
Invoke-RestMethod "http://${serverIp}:18080/api/health"
```

```powershell
$body = [Text.Encoding]::UTF8.GetBytes((@{question='인턴제도'} | ConvertTo-Json -Compress))
Invoke-RestMethod -Method Post -Uri "http://${serverIp}:18080/api/chat" -ContentType 'application/json; charset=utf-8' -Body $body -TimeoutSec 180
```

브라우저에서 기존 주소 `http://서버주소:18080`을 열고 `인턴`, `인턴제도`, 일반 검색 질문과 문서 출처 열기를 확인합니다. 백엔드가 `healthy`이며 `127.0.0.1:18000`을 사용하고, 다른 서비스가 실행 중인지 `docker ps`에서 확인합니다.

```powershell
ssh -p $sshPort $linuxServer 'docker top chat-bot-docker-backend-1 -eo pid,args'
```

```powershell
ssh -p $sshPort $linuxServer 'nvidia-smi -i 1 --query-compute-apps=gpu_uuid,pid,process_name,used_gpu_memory --format=csv'
```

컨테이너의 호스트 PID가 GPU 1번의 Python 프로세스와 같은지 확인합니다.

## 문제 시 이전 백엔드 복구

기존 이미지와 모델·인덱스가 서버에 있는 상태에서 아래 명령을 실행합니다. 초기 Compose 설정이 기존 모델을 불러옵니다.

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && CHATBOT_HTTP_PORT=18080 CHATBOT_UID=$(id -u) CHATBOT_GID=$(id -g) docker compose -p chat-bot-docker -f compose.yaml -f compose.gpu.yaml -f compose.ports.yaml up -d --no-deps --no-build --pull never --wait --wait-timeout 240 backend'
```

```powershell
ssh -p $sshPort $linuxServer "docker inspect --format '{{.Config.Image}}' chat-bot-docker-backend-1"
```

```powershell
Invoke-RestMethod "http://${serverIp}:18080/api/health"
```

`chat-bot-backend:gpu1`과 `model_loaded: true`를 확인하고 브라우저에서 기존 질문을 실행합니다. 새 모델로 다시 전환할 때에는 위의 운영 전환 명령을 사용합니다.

## 운영 기록

전환한 이미지 태그, GPU 1번의 UUID와 사용 메모리, 검증한 검색 유사도 기준, 질문별 출처 확인 결과, 첫 요청과 이후 요청의 시간을 기록합니다. 현재 컨테이너를 중지하고 그대로 시작하는 명령은 [Docker Step 08](Docker-Step08.md)에서 확인합니다.
