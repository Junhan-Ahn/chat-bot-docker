# 모델 교체 Step 06 — Gemma 전용 Ubuntu 디렉터리로 전송

[Step 05](Change_model05.md)의 이미지 tar, 체크섬, 모델 설정 파일을 사용합니다. 새 프로젝트 이름과 디렉터리는 `chat-bot-gemma-docker`입니다. 프런트엔드는 `18081`, 백엔드는 `127.0.0.1:18001`을 사용합니다. 기존 `chat-bot-docker`는 `18080`에서 동작을 이어갑니다.

## 서버 포트와 파일 경로 준비

Windows PowerShell에 SSH 정보가 없으면 먼저 설정합니다.

```powershell
$linuxServer = Read-Host 'SSH 계정@서버'
$sshPort = Read-Host 'SSH 포트 (기본 22)'
if (-not $sshPort) { $sshPort = '22' }
```

```powershell
ssh -p $sshPort $linuxServer "ss -H -ltn '( sport = :18001 or sport = :18081 )'"
```

```powershell
ssh -p $sshPort $linuxServer 'docker ps --format "table {{.Names}}\t{{.Ports}}"'
```

두 포트가 비어 있으면 새 디렉터리를 준비합니다.

```powershell
ssh -p $sshPort $linuxServer 'mkdir -p ~/chat-bot-gemma-docker/models ~/chat-bot-gemma-docker/data/processed ~/chat-bot-gemma-docker/data/index'
```

## Gemma 전용 Compose 파일 준비

GPU 1번은 기존과 같은 물리 L4입니다. 두 백엔드를 함께 실행할 때는 GPU 메모리 사용량을 합산합니다. 프런트엔드는 서버에 이미 있는 이미지를 사용해 새 컨테이너로 실행합니다. 첫 테스트에서는 프런트엔드도 Ubuntu 내부 주소에 바인딩됩니다.

```powershell
$deploy = 'D:\chat-bot-model-deploy'
$work = 'D:\chat-bot-docker-change-model'
$tarName = 'chat-bot-backend-gemma4-12b-eg2-v1-linux-amd64.tar'
```

```powershell
@'
services:
  backend:
    platform: linux/amd64
    user: "${CHATBOT_UID:-1000}:${CHATBOT_GID:-1000}"
    volumes:
      - type: bind
        source: ./models
        target: /app/models
        read_only: true
        bind:
          create_host_path: false
      - type: bind
        source: ./data/processed
        target: /app/data/processed
        read_only: true
        bind:
          create_host_path: false
      - type: bind
        source: ./data/index
        target: /app/data/index
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:18001:8000"
    environment:
      NVIDIA_DRIVER_CAPABILITIES: compute,utility
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              device_ids: ["1"]
              capabilities: [gpu]
    healthcheck:
      test: ["CMD", "python", "-c", "from json import load; from urllib.request import urlopen; assert load(urlopen('http://127.0.0.1:8000/health', timeout=3))['model_loaded']"]
      start_period: 60s
      interval: 10s
      timeout: 5s
      retries: 6

  frontend:
    image: chat-bot-frontend:linux-amd64
    platform: linux/amd64
    environment:
      CHATBOT_FRONTEND_HOST: "0.0.0.0"
      CHATBOT_FRONTEND_PORT: "8080"
      CHATBOT_BACKEND: "http://backend:8000"
    ports:
      - "${CHATBOT_FRONTEND_BIND_IPV4:-127.0.0.1}:18081:8080"
    depends_on:
      backend:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "python", "-c", "from json import load; from urllib.request import urlopen; assert load(urlopen('http://127.0.0.1:8080/api/health', timeout=3))['model_loaded']"]
      interval: 10s
      timeout: 5s
      retries: 6
'@ | Set-Content -LiteralPath (Join-Path $deploy 'compose.gemma.yaml') -Encoding ascii
```

```powershell
Set-Location $deploy
```

```powershell
docker --context desktop-linux compose -p chat-bot-gemma-docker -f compose.gemma.yaml -f compose.model.yaml config --images
```

## Ubuntu로 이미지와 모델 전송

```powershell
scp -P $sshPort $tarName "$tarName.sha256" .\compose.gemma.yaml .\compose.model.yaml "${linuxServer}:chat-bot-gemma-docker/"
```

```powershell
Set-Location $work
```

```powershell
scp -P $sshPort .\models\gemma-4-12b-it-Q4_K_M.gguf "${linuxServer}:chat-bot-gemma-docker/models/"
```

```powershell
scp -P $sshPort -r .\models\embeddinggemma-2 "${linuxServer}:chat-bot-gemma-docker/models/"
```

## 같은 데이터로 만든 원본과 인덱스 전송

원본 `chunks.json`은 Step 04의 인덱스 생성에 사용한 Windows 작업 복사본에서 함께 전송합니다. 새 프런트엔드의 출처 열기에도 이 파일을 사용합니다.

```powershell
scp -P $sshPort .\data\processed\chunks.json "${linuxServer}:chat-bot-gemma-docker/data/processed/"
```

```powershell
scp -P $sshPort -r .\data\index\embeddinggemma-2 "${linuxServer}:chat-bot-gemma-docker/data/index/"
```

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath '.\data\processed\chunks.json','.\models\gemma-4-12b-it-Q4_K_M.gguf','.\models\embeddinggemma-2\model.safetensors'
```

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-gemma-docker && sha256sum data/processed/chunks.json models/gemma-4-12b-it-Q4_K_M.gguf models/embeddinggemma-2/model.safetensors'
```

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-gemma-docker && ls -lh models/embeddinggemma-2/model.safetensors data/index/embeddinggemma-2/documents.faiss data/index/embeddinggemma-2/metadata.json'
```

## tar 검증 및 로드

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-gemma-docker && sha256sum -c chat-bot-backend-gemma4-12b-eg2-v1-linux-amd64.tar.sha256'
```

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-gemma-docker && docker image load --input chat-bot-backend-gemma4-12b-eg2-v1-linux-amd64.tar'
```

```powershell
ssh -p $sshPort $linuxServer "docker image inspect --format '{{.Os}}/{{.Architecture}}' chat-bot-backend:gemma4-12b-eg2-v1 chat-bot-frontend:linux-amd64"
```

두 이미지가 `linux/amd64`로 확인되면 [Step 07](Change_model07.md)로 이동합니다.

## 전송 및 로드 결과

- 새 디렉터리 `~/chat-bot-gemma-docker`와 하위 모델·데이터 디렉터리를 만들기 전, 서버 리스너와 Docker 포트 목록에서 `18001`과 `18081`이 비어 있음을 확인했습니다.
- 이미지 tar, 체크섬, `compose.gemma.yaml`, `compose.model.yaml`을 전송했습니다. 이미지 tar 전송 시간은 6분 15초였습니다.
- `chunks.json`, Gemma 4 GGUF, EmbeddingGemma 2의 `model.safetensors`는 Windows와 Ubuntu의 SHA256이 각각 일치했습니다. FAISS 파일과 메타데이터도 새 디렉터리에 전송했습니다.
- 서버에서 이미지 tar 체크섬이 `OK`였고 `Loaded image: chat-bot-backend:gemma4-12b-eg2-v1`을 확인했습니다.
