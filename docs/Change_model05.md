# 모델 교체 Step 05 — Windows에서 GPU 이미지 빌드 및 저장

[Step 04](Change_model04.md)에서 새 인덱스와 검색 결과를 확인한 뒤 진행합니다. Windows Docker Desktop에서 Linux AMD64용 백엔드만 빌드합니다. Ubuntu에서 사용 중인 프런트엔드 이미지는 그대로 사용합니다.

## 새 백엔드 이미지 확인

```powershell
Set-Location $work
```

```powershell
docker --context desktop-linux buildx build --load --platform linux/amd64 --target backend-gpu --tag chat-bot-backend:gemma4-12b-eg2-v1 .
```

```powershell
docker --context desktop-linux image inspect --format '{{.Os}}/{{.Architecture}}' chat-bot-backend:gemma4-12b-eg2-v1
```

```powershell
docker --context desktop-linux run --rm --pull=never --entrypoint python chat-bot-backend:gemma4-12b-eg2-v1 -c "from importlib.metadata import version; print(version('llama-cpp-python')); print(version('sentence-transformers'))"
```

`linux/amd64`, `0.3.29`, `6.1.0`을 확인합니다. 실제 모델 로딩과 GPU 오프로딩은 Ubuntu의 Step 07에서 확인합니다.

## 이미지 tar와 체크섬 저장

```powershell
$tarName = 'chat-bot-backend-gemma4-12b-eg2-v1-linux-amd64.tar'
$archive = Join-Path $deploy $tarName
```

```powershell
docker --context desktop-linux image save --output $archive chat-bot-backend:gemma4-12b-eg2-v1
```

```powershell
$digest = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant()
[IO.File]::WriteAllText("$archive.sha256", "$digest  $tarName" + [char]10, [Text.Encoding]::ASCII)
```

## 새 백엔드 설정 파일 생성

운영 설정에 추가할 파일은 새 이미지, GGUF 경로, 검색 기준만 지정합니다. 생성 모델은 GPU에 오프로딩하고, 임베딩은 Step 03의 코드에서 CPU로 지정합니다.

```powershell
if ($similarity -notmatch '^(0(\.[0-9]+)?|1(\.0+)?)$') { throw '검증한 유사도 기준을 소수점 형식으로 지정하세요.' }
$modelCompose = @'
services:
  backend:
    image: chat-bot-backend:gemma4-12b-eg2-v1
    environment:
      CHATBOT_MODEL_PATH: /app/models/gemma-4-12b-it-Q4_K_M.gguf
      CHATBOT_N_GPU_LAYERS: "-1"
      CHATBOT_SEMANTIC_MIN_SIMILARITY: "__SIMILARITY__"
      HF_HUB_OFFLINE: "1"
'@
[IO.File]::WriteAllText((Join-Path $deploy 'compose.model.yaml'), $modelCompose.Replace('__SIMILARITY__', $similarity) + [char]10, [Text.UTF8Encoding]::new($false))
```

테스트 전용 설정은 호스트 GPU 1번을 지정하고 Ubuntu 내부의 `127.0.0.1:18081`에서만 요청을 받습니다.

```powershell
$testCompose = @'
services:
  backend:
    platform: linux/amd64
    user: "${CHATBOT_UID:-1000}:${CHATBOT_GID:-1000}"
    volumes:
      - ./models:/app/models:ro
      - ./data/processed:/app/data/processed:ro
      - ./data/index:/app/data/index:ro
    ports:
      - "127.0.0.1:18081:8000"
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
'@
[IO.File]::WriteAllText((Join-Path $deploy 'compose.model-test.yaml'), $testCompose + [char]10, [Text.UTF8Encoding]::new($false))
```

```powershell
Get-ChildItem -LiteralPath $deploy | Select-Object Name,Length
```

파일 네 개를 확인하면 [Step 06](Change_model06.md)에서 Ubuntu로 옮깁니다.
