# Docker Step 02 — Windows에서 Linux 이미지 빌드 및 저장

NVIDIA L4 서버용 배포는 `compose.yaml`과 `compose.gpu.yaml`을 함께 사용합니다. Windows의 Linux 컨테이너 엔진에서 백엔드·프런트엔드 이미지를 만들고, Ubuntu 서버에는 저장한 이미지 파일을 전달합니다.

| 이미지 | 동작 |
| --- | --- |
| `chat-bot-backend:gpu1` | Linux AMD64에서 FastAPI, CUDA Llama와 FAISS를 실행합니다. 서버에서 실행할 때 호스트 GPU 1번을 연결합니다. |
| `chat-bot-frontend:linux-amd64` | 브라우저 화면을 제공하고 `http://backend:8000`으로 API 요청을 전달합니다. |

## 1. Windows PowerShell에서 Docker 엔진 확인

Docker와 WSL 2가 없는 Windows PC에서 최초 설치할 때는 관리자 PowerShell을 사용합니다. 설치 후 Docker Desktop을 시작합니다.

```powershell
winget.exe install --id Microsoft.WSL --exact --source winget --accept-source-agreements --disable-interactivity
winget.exe install --id Docker.DockerDesktop --exact --source winget --accept-source-agreements --disable-interactivity
wsl.exe --status
docker desktop start --detach
docker desktop status
```

설치 직후에도 기존 PowerShell에서 Docker나 자격 증명 도구를 찾지 못하면 새 PowerShell을 열거나 현재 창에 경로를 추가합니다.

```powershell
$env:Path = "C:\Program Files\Docker\Docker\resources\bin;$env:Path"
```

```powershell
Set-Location 'D:\chat-bot-docker'
docker compose version
docker info --format '{{.OSType}}'
```

`docker info`에서 `linux`가 나오면 진행합니다. 이미지 빌드는 Windows의 Linux 엔진에서 완료하고, GPU는 Ubuntu에서 백엔드 컨테이너를 실행할 때 연결합니다.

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
[IO.File]::WriteAllText("$archive.sha256", "$hash  chat-bot-gpu1-linux-amd64.tar`n", [Text.Encoding]::ASCII)
Copy-Item -LiteralPath '.\compose.yaml','.\compose.gpu.yaml' -Destination $deployDir
Get-ChildItem -LiteralPath $deployDir | Select-Object Name, Length
```

이미지 파일과 Compose 설정을 [Step 03](Docker-Step03.md)에서 서버로 전송합니다. GPU 변경 파일과 서버 확인 기준은 [GPU 1번 배포 기록](Docker-GPU1.md)에 있습니다.

## HTTPS 인증서 오류가 있는 Windows 빌드 환경

패키지 서버의 인증서 체인을 Windows에서 검증한 후, 이미 신뢰하는 공개 루트만 BuildKit 시크릿으로 넘깁니다. 임시 번들은 빌드 중 pip에서 사용합니다.

```powershell
Set-Location 'D:\chat-bot-docker'
$trustedRoots = @{}
Get-ChildItem Cert:\LocalMachine\Root, Cert:\CurrentUser\Root | ForEach-Object {
    $trustedRoots[$_.Thumbprint] = $_
}

$verifiedRoots = @{}
$packageHosts = @(
    'download.pytorch.org', 'download-r2.pytorch.org',
    'github.com', 'release-assets.githubusercontent.com',
    'pypi.org', 'files.pythonhosted.org'
)
foreach ($packageHost in $packageHosts) {
    $socket = [Net.Sockets.TcpClient]::new()
    try {
        $socket.Connect($packageHost, 443)
        $stream = [Net.Security.SslStream]::new($socket.GetStream(), $false)
        try {
            $stream.AuthenticateAsClient($packageHost)
            $leaf = [Security.Cryptography.X509Certificates.X509Certificate2]::new($stream.RemoteCertificate)
            $chain = [Security.Cryptography.X509Certificates.X509Chain]::new()
            try {
                if (-not $chain.Build($leaf)) { throw "인증서 체인 검증 실패: $packageHost" }
                $root = $chain.ChainElements[$chain.ChainElements.Count - 1].Certificate
                if (-not $trustedRoots.ContainsKey($root.Thumbprint)) { throw "Windows 신뢰 저장소에서 루트를 찾지 못함: $packageHost" }
                $verifiedRoots[$root.Thumbprint] = $trustedRoots[$root.Thumbprint]
            }
            finally { $chain.Dispose(); $leaf.Dispose() }
        }
        finally { $stream.Dispose() }
    }
    finally { $socket.Dispose() }
}

$buildCa = Join-Path $env:TEMP 'chat-bot-build-ca.pem'
$pem = foreach ($root in $verifiedRoots.Values) {
    "-----BEGIN CERTIFICATE-----"
    [Convert]::ToBase64String($root.RawData, [Base64FormattingOptions]::InsertLineBreaks)
    "-----END CERTIFICATE-----"
}
$pem | Set-Content -LiteralPath $buildCa -Encoding ascii

docker compose -f compose.yaml -f compose.gpu.yaml build frontend
if ($LASTEXITCODE -ne 0) { throw '프런트엔드 빌드 실패' }
docker buildx build --load --platform linux/amd64 --target backend-gpu --secret "id=docker_build_ca,src=$buildCa" -t chat-bot-backend:gpu1 .
if ($LASTEXITCODE -ne 0) { throw 'GPU 백엔드 빌드 실패' }
```

두 빌드가 끝나면 위의 이미지 확인과 저장 명령을 실행합니다.

## 로컬 빌드 기록

2026-12-09에 Windows의 WSL 2 기반 Docker Desktop에서 두 `linux/amd64` 이미지를 빌드하고 저장했습니다. `D:\chat-bot-docker-deploy\chat-bot-gpu1-linux-amd64.tar`의 이미지 목록에서 `chat-bot-backend:gpu1`과 `chat-bot-frontend:linux-amd64`를 확인했습니다. 아카이브 크기는 3,201,451,008바이트입니다.

Windows에서 프런트엔드 이미지를 실행해 HTTP 200 응답을 확인했습니다. GPU 백엔드 이미지에서 사용자 공간 CUDA 라이브러리 링크를 확인했습니다. 배포 tar의 SHA-256은 두 방식으로 계산해 일치하는 것을 확인했습니다.

`1efcc160484024d06e6b66c99275095e4644fe3ed2906220d8b99379d4df1a2f`


## 2026-12-09 실행 기록

- 최초 `wsl.exe --install --no-distribution` 실행 후 관리자 PowerShell에서 위 `Microsoft.WSL` 패키지 설치 명령을 사용했습니다. `wsl.exe --status`에서 기본 버전 2를 확인했습니다.
- Docker Desktop 설치 중 파일 잠금이 발생해 설치를 다시 실행했습니다. 설치 후 Linux 엔진으로 실행되는 것을 확인했습니다.
- 새 Docker 설치 경로를 현재 PowerShell의 `PATH`에 추가해 `docker-credential-desktop`을 찾도록 한 뒤 이미지 빌드를 다시 진행했습니다.
- 이미지 빌드 중 PyTorch HTTPS 인증서 검증 오류가 발생했습니다. 위 인증서 확인 절차로 Windows에서 검증된 루트를 준비해 GPU 백엔드의 BuildKit 시크릿으로 전달했습니다.
- 두 `linux/amd64` 이미지와 Compose 파일 두 개를 `D:\chat-bot-docker-deploy`에 준비했습니다. 프런트엔드 이미지의 HTTP 200 응답과 배포 아카이브의 체크섬을 확인했습니다.

빌드에 사용한 로컬 엔진을 다시 확인하는 명령입니다.

```powershell
docker --context desktop-linux info --format '{{.OSType}}/{{.Architecture}}'
```

배포용 CUDA 백엔드와 프런트엔드는 [Step 03](Docker-Step03.md)으로 전송합니다.
