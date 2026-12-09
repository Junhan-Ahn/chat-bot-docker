# Docker Step 03 — 이미지와 실행 데이터 전송

[Step 02](Docker-Step02.md)에서 저장한 Linux 이미지 파일, 체크섬, Compose 파일 두 개를 Ubuntu 서버로 전송합니다. 로컬의 GGUF·임베딩 모델과 실행용 검색 데이터는 컨테이너에 별도로 마운트합니다. 로컬의 문서 조각과 FAISS 벡터는 각각 3,655개로 일치합니다.

## 1. SSH 접속 후 Linux 셸에서 대상 폴더 만들기

```bash
mkdir -p "$HOME/chat-bot-docker/data/processed" "$HOME/chat-bot-docker/data/index"
```

## 2. 별도 Windows PowerShell에서 배포 파일 전송

```powershell
$linuxServer = Read-Host 'SSH 계정@서버'
$sshPort = Read-Host 'SSH 포트 (기본 22)'
if (-not $sshPort) { $sshPort = '22' }

Set-Location 'D:\chat-bot-docker-deploy'
scp -P $sshPort .\chat-bot-gpu1-linux-amd64.tar .\chat-bot-gpu1-linux-amd64.tar.sha256 .\compose.yaml .\compose.gpu.yaml "${linuxServer}:chat-bot-docker/"
if ($LASTEXITCODE -ne 0) { throw '이미지 또는 Compose 파일 전송 실패' }
```

서버에 같은 모델과 데이터가 이미 있으면 아래 데이터 전송 단계는 건너뛸 수 있습니다. 처음 배포하는 경우에는 Windows PowerShell에서 아래 명령을 실행합니다.

```powershell
Set-Location 'D:\chat-bot-docker'

scp -P $sshPort -r .\models "${linuxServer}:chat-bot-docker/"
if ($LASTEXITCODE -ne 0) { throw '모델 전송 실패' }

scp -P $sshPort .\data\processed\chunks.json "${linuxServer}:chat-bot-docker/data/processed/"
if ($LASTEXITCODE -ne 0) { throw '문서 조각 전송 실패' }

scp -P $sshPort .\data\index\documents.faiss .\data\index\metadata.json "${linuxServer}:chat-bot-docker/data/index/"
if ($LASTEXITCODE -ne 0) { throw '검색 인덱스 전송 실패' }
```

## 3. Linux 셸에서 전송 파일 확인

```bash
cd "$HOME/chat-bot-docker"
sha256sum -c chat-bot-gpu1-linux-amd64.tar.sha256 &&
test -s compose.yaml && test -s compose.gpu.yaml &&
test -s models/Llama-3.2-3B-Instruct-Q4_K_M.gguf &&
test -s models/ko-sroberta-multitask/model.safetensors &&
test -s data/processed/chunks.json &&
test -s data/index/documents.faiss &&
test -s data/index/metadata.json &&
printf 'IMAGES_AND_RUNTIME_FILES_OK\n'
```

`IMAGES_AND_RUNTIME_FILES_OK`가 표시되면 [Step 04](Docker-Step04.md)로 진행합니다.
