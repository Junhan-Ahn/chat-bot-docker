# Docker Step 03 — Linux 서버로 소스와 데이터 전송

로컬 `D:\chat-bot-docker`에서 GGUF 및 임베딩 모델 파일을 확인했습니다. `chunks.json`과 `metadata.json`은 같은 문서 조각 3,655개를 담고 있고, FAISS 인덱스에도 벡터 3,655개가 있습니다. 아래 명령으로 소스와 실행에 필요한 데이터만 Linux 서버에 전송합니다.

## 1. SSH 접속 후 Linux 셸에서 대상 폴더 만들기

```bash
mkdir -p "$HOME/chat-bot-docker/data/processed" "$HOME/chat-bot-docker/data/index"
```

## 2. 별도 Windows PowerShell에서 파일 전송

서버 접속에 사용한 계정과 주소를 입력합니다. SSH 포트가 기본값이면 Enter를 누릅니다. 소스 아카이브에는 앱 코드, 화면 자산, Docker 설정이 들어갑니다. 모델과 검색 데이터는 같은 서버에 별도 파일로 전송합니다.

```powershell
Set-Location 'D:\chat-bot-docker'
$linuxServer = Read-Host 'SSH 계정@서버'
$sshPort = Read-Host 'SSH 포트 (기본 22)'
if (-not $sshPort) { $sshPort = '22' }

$archive = Join-Path $env:TEMP 'chat-bot-docker-source.tar'
$entries = @(
    'Dockerfile', 'compose.yaml', '.dockerignore', 'requirements-docker.txt',
    'frontend/server.py', 'frontend/index.html', 'frontend/document.html',
    'frontend/app.js', 'frontend/styles.css', 'frontend/assets'
)
$entries += Get-ChildItem .\app -File -Filter '*.py' | ForEach-Object { 'app/' + $_.Name }

tar.exe -cf $archive @entries
if ($LASTEXITCODE -ne 0) { throw '소스 아카이브 생성 실패' }

Push-Location $env:TEMP
try {
    scp -P $sshPort .\chat-bot-docker-source.tar "${linuxServer}:chat-bot-docker/"
    if ($LASTEXITCODE -ne 0) { throw '소스 전송 실패' }
}
finally {
    Pop-Location
}

scp -P $sshPort -r .\models "${linuxServer}:chat-bot-docker/"
if ($LASTEXITCODE -ne 0) { throw '모델 전송 실패' }

scp -P $sshPort .\data\processed\chunks.json "${linuxServer}:chat-bot-docker/data/processed/"
if ($LASTEXITCODE -ne 0) { throw '문서 조각 전송 실패' }

scp -P $sshPort .\data\index\documents.faiss .\data\index\metadata.json "${linuxServer}:chat-bot-docker/data/index/"
if ($LASTEXITCODE -ne 0) { throw '검색 인덱스 전송 실패' }
```

## 3. Linux 셸에서 압축 풀기 및 파일 확인

```bash
cd "$HOME/chat-bot-docker"
tar -xf chat-bot-docker-source.tar &&
test -s Dockerfile && test -s compose.yaml &&
test -s models/Llama-3.2-3B-Instruct-Q4_K_M.gguf &&
test -s models/ko-sroberta-multitask/model.safetensors &&
test -s data/processed/chunks.json &&
test -s data/index/documents.faiss &&
test -s data/index/metadata.json &&
printf 'SOURCE_AND_RUNTIME_FILES_OK\n'
```

`SOURCE_AND_RUNTIME_FILES_OK`가 표시되면 [Step 04](Docker-Step04.md)로 진행합니다. 로컬 소스 아카이브와 데이터 검증은 완료했고, 서버 전송과 파일 확인 결과는 서버에서 실행한 뒤 기록합니다.
