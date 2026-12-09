# Docker Step 02 — Windows에서 Linux 이미지 빌드 및 저장

NVIDIA L4 서버용 배포는 `compose.yaml`과 `compose.gpu.yaml`을 함께 사용합니다. Windows의 Linux 컨테이너 엔진에서 백엔드·프런트엔드 이미지를 만들고, Ubuntu 서버에는 저장한 이미지 파일을 전달합니다.

| 이미지 | 동작 |
| --- | --- |
| `chat-bot-backend:gpu1` | Linux AMD64에서 FastAPI, CUDA Llama와 FAISS를 실행합니다. 서버에서 실행할 때 호스트 GPU 1번을 연결합니다. |
| `chat-bot-frontend:linux-amd64` | 브라우저 화면을 제공하고 `http://backend:8000`으로 API 요청을 전달합니다. |

## 1. Windows PowerShell에서 Docker 엔진 확인

```powershell
Set-Location 'D:\chat-bot-docker'
docker compose version
docker info --format '{{.OSType}}'
```

`docker info`에서 `linux`가 나오면 진행합니다. Windows에서 이미지를 빌드할 때는 CUDA GPU 연결이 필요하지 않습니다. GPU는 Ubuntu 서버에서 백엔드 컨테이너를 실행할 때 연결합니다.

## 2. Windows PowerShell에서 이미지 빌드

```powershell
$composeFiles = @('-f', 'compose.yaml', '-f', 'compose.gpu.yaml')
docker compose @composeFiles config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Compose 설정 검사 실패' }

docker compose @composeFiles build
if ($LASTEXITCODE -ne 0) { throw 'Linux 이미지 빌드 실패' }

docker image inspect --format '{{.Os}}/{{.Architecture}} {{.Id}}' chat-bot-backend:gpu1 chat-bot-frontend:linux-amd64
```

두 이미지가 모두 `linux/amd64`인지 확인합니다. GPU 백엔드는 CUDA 12.8.1 런타임과 Python 3.12를 사용하며 `llama-cpp-python` 0.3.16의 CUDA 12.4 wheel을 설치합니다. 문서 임베딩에는 PyTorch CPU wheel을 사용합니다. [.dockerignore](../.dockerignore)는 코드와 화면 자산만 빌드 컨텍스트에 포함합니다.

## 3. 두 이미지를 한 파일로 저장

```powershell
$deployDir = 'D:\chat-bot-docker-deploy'
New-Item -ItemType Directory -Force $deployDir | Out-Null
$archive = Join-Path $deployDir 'chat-bot-gpu1-linux-amd64.tar'

docker image save --output $archive chat-bot-backend:gpu1 chat-bot-frontend:linux-amd64
if ($LASTEXITCODE -ne 0) { throw '이미지 저장 실패' }

$hash = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant()
"$hash  chat-bot-gpu1-linux-amd64.tar" | Set-Content -LiteralPath "$archive.sha256" -Encoding ascii
Copy-Item -LiteralPath '.\compose.yaml','.\compose.gpu.yaml' -Destination $deployDir
Get-ChildItem -LiteralPath $deployDir | Select-Object Name, Length
```

이미지 파일과 Compose 설정을 [Step 03](Docker-Step03.md)에서 서버로 전송합니다. GPU 변경 파일과 서버 확인 기준은 [GPU 1번 배포 기록](Docker-GPU1.md)에 있습니다.
