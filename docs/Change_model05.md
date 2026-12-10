# 모델 교체 Step 05 — Windows에서 GPU 이미지 빌드 및 저장

[Step 04](Change_model04.md)에서 새 인덱스와 검색 결과를 확인한 뒤 진행합니다. Windows Docker Desktop에서 Linux AMD64용 백엔드만 빌드합니다. Ubuntu에서 사용 중인 프런트엔드 이미지는 그대로 사용합니다.

## Docker 의존성 패치

Step 04에서 확인한 `Pillow==13.0.0`을 `requirements-docker.txt`에 추가합니다. `Dockerfile`의 CPU 빌드와 GPU 빌드에 `torchvision==0.29.2+cpu`를 추가합니다. 두 대상 모두 Pillow와 TorchVision을 가져올 수 있고 PyTorch가 CPU 버전인지 검사합니다. Gemma 4의 CUDA 실행은 기존 llama.cpp GPU wheel을 사용합니다.

```powershell
$dockerPatch = Join-Path $deploy 'docker-embeddinggemma-deps.patch'
$patch = @'
--- a/Dockerfile
+++ b/Dockerfile
@@ -12,7 +12,7 @@
 COPY requirements-docker.txt /tmp/requirements-docker.txt
 ENV CMAKE_ARGS="-DGGML_NATIVE=OFF -DGGML_CUDA=OFF"
 
-RUN /opt/venv/bin/pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu 'torch==2.15.0+cpu' \
+RUN /opt/venv/bin/pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu 'torch==2.15.0+cpu' 'torchvision==0.29.2+cpu' \
     && /opt/venv/bin/pip install --no-cache-dir --no-binary llama-cpp-python -r /tmp/requirements-docker.txt \
     && /opt/venv/bin/pip check
 
@@ -25,7 +25,7 @@
 COPY --from=backend-build /opt/venv /opt/venv
 ENV PATH="/opt/venv/bin:$PATH" HOME=/tmp HF_HUB_OFFLINE=1
 
-RUN python -c "from llama_cpp import Llama; import fastapi, uvicorn, faiss, sentence_transformers, torch; assert torch.version.cuda is None"
+RUN python -c "from llama_cpp import Llama; import fastapi, uvicorn, faiss, sentence_transformers, torch, torchvision, PIL; assert torch.version.cuda is None"
 
 WORKDIR /app
 COPY app/ ./app/
@@ -49,10 +49,11 @@
         cat /etc/ssl/certs/ca-certificates.crt /run/secrets/docker_build_ca > /tmp/pip-ca-bundle.pem; \
         export PIP_CERT=/tmp/pip-ca-bundle.pem; \
     fi \
-    && python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu 'torch==2.15.0+cpu' \
+    && python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu 'torch==2.15.0+cpu' 'torchvision==0.29.2+cpu' \
     && python -m pip install --no-cache-dir -r /tmp/requirements-docker.txt \
        'llama-cpp-python @ https://github.com/abetlen/llama-cpp-python/releases/download/v0.3.29-cu124/llama_cpp_python-0.3.29-py3-none-manylinux_2_35_x86_64.whl' \
     && python -m pip check \
+    && python -c "import torch, torchvision, PIL; assert torch.version.cuda is None" \
     && rm -f /tmp/pip-ca-bundle.pem
 
 WORKDIR /app
--- a/requirements-docker.txt
+++ b/requirements-docker.txt
@@ -6,3 +6,4 @@
 faiss-cpu==1.16.1
 sentence-transformers==6.1.0
 torch==2.15.0
+Pillow==13.0.0
'@
[IO.File]::WriteAllText($dockerPatch, ($patch -replace '\r\n', [string][char]10) + [char]10, [Text.UTF8Encoding]::new($false))
```

```powershell
git apply --check $dockerPatch
```

```powershell
git apply $dockerPatch
```

## 새 백엔드 이미지 빌드 및 확인

```powershell
Set-Location $work
```

```powershell
docker --context desktop-linux buildx build --load --platform linux/amd64 --target backend-gpu --tag chat-bot-backend:gemma4-12b-eg2-v1 .
```

Docker의 Linux 빌드 환경에서 `CERTIFICATE_VERIFY_FAILED`가 발생하면 같은 PowerShell 창에 아래 명령을 입력합니다. TLS 호스트 검증과 Windows 인증서 체인 검증을 통과한 공개 루트만 PEM에 저장하고 BuildKit 시크릿으로 전달합니다.

```powershell
$buildCa = Join-Path $env:TEMP 'chat-bot-build-ca.pem'
```

```powershell
& {
    $ErrorActionPreference = 'Stop'
    $roots = @{}
    $hosts = @(
        'download.pytorch.org', 'download-r2.pytorch.org',
        'pypi.org', 'files.pythonhosted.org',
        'github.com', 'release-assets.githubusercontent.com'
    )

    foreach ($packageHost in $hosts) {
        $socket = [Net.Sockets.TcpClient]::new()
        try {
            $socket.Connect($packageHost, 443)
            $stream = [Net.Security.SslStream]::new($socket.GetStream(), $false)
            try {
                $stream.AuthenticateAsClient($packageHost)
                $leaf = [Security.Cryptography.X509Certificates.X509Certificate2]::new($stream.RemoteCertificate)
                $chain = [Security.Cryptography.X509Certificates.X509Chain]::new()
                try {
                    if (-not $chain.Build($leaf)) { throw "Certificate verification failed: $packageHost" }
                    $root = $chain.ChainElements[$chain.ChainElements.Count - 1].Certificate
                    $roots[$root.Thumbprint] = [Convert]::ToBase64String($root.RawData, [Base64FormattingOptions]::InsertLineBreaks)
                    Write-Host "TLS OK: $packageHost"
                }
                finally { $chain.Dispose(); $leaf.Dispose() }
            }
            finally { $stream.Dispose() }
        }
        finally { $socket.Dispose() }
    }

    $pem = foreach ($certificate in $roots.Values) {
        '-----BEGIN CERTIFICATE-----'
        $certificate
        '-----END CERTIFICATE-----'
    }
    $pem | Set-Content -LiteralPath $buildCa -Encoding ascii
}
```

```powershell
Get-Item -LiteralPath $buildCa | Select-Object Name,Length
```

PEM 크기가 0보다 크면 아래 명령으로 빌드합니다.

```powershell
docker --context desktop-linux buildx build --load --platform linux/amd64 --target backend-gpu --secret "id=docker_build_ca,src=$buildCa" --tag chat-bot-backend:gemma4-12b-eg2-v1 .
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

## 빌드 및 저장 결과

- `chat-bot-backend:gemma4-12b-eg2-v1`을 `linux/amd64`로 빌드했고, 빌드 시간은 538.3초였습니다.
- 컨테이너에서 `llama-cpp-python 0.3.29`, `sentence-transformers 6.1.0`, `torch 2.15.0+cpu`, `torchvision 0.29.2+cpu`, `Pillow 13.0.0`을 확인했습니다.
- `chat-bot-backend-gemma4-12b-eg2-v1-linux-amd64.tar`는 4,436,459,008바이트입니다. SHA256 `c5489a3b5b460d5f94edad1b4f2c52c97b504e0778cb7f5fab5c6036582ce623`가 체크섬 파일과 일치했습니다.
- 테스트 Compose 설정에서 GPU `1`, `127.0.0.1:18081`, 유사도 기준 `0.72`를 확인했습니다. Ubuntu에서 실제 모델 로딩과 GPU 사용은 [Step 07](Change_model07.md)에서 확인합니다.
