# Docker Step 03 — PowerShell에서 이미지와 실행 데이터 전송

[Step 02](Docker-Step02.md)에서 저장한 이미지 tar, 체크섬, Compose 파일 두 개를 Ubuntu 서버로 옮깁니다. 아래 명령은 Windows PowerShell에서 실행하며, `ssh`로 서버 폴더를 준비합니다.

## 1. 접속 정보와 전송 폴더 준비

```powershell
$linuxServer = Read-Host 'SSH 계정@서버'
$sshPort = Read-Host 'SSH 포트 (기본 22)'
if (-not $sshPort) { $sshPort = '22' }

ssh -p $sshPort $linuxServer 'mkdir -p ~/chat-bot-docker'
if ($LASTEXITCODE -ne 0) { throw '서버 프로젝트 폴더 생성 실패' }

ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && mkdir -p data/processed data/index'
if ($LASTEXITCODE -ne 0) { throw '서버 검색 데이터 폴더 생성 실패' }
```

## 2. 이미지와 Compose 파일 전송

```powershell
Set-Location 'D:\chat-bot-docker-deploy'
scp -P $sshPort .\chat-bot-gpu1-linux-amd64.tar .\chat-bot-gpu1-linux-amd64.tar.sha256 .\compose.yaml .\compose.gpu.yaml "${linuxServer}:chat-bot-docker/"
if ($LASTEXITCODE -ne 0) { throw '이미지 또는 Compose 파일 전송 실패' }
```

서버에 같은 모델과 검색 데이터가 있다면 아래 부분을 건너뛸 수 있습니다. 처음 배포할 때는 별도 파일로 보냅니다.

```powershell
Set-Location 'D:\chat-bot-docker'
scp -P $sshPort -r .\models "${linuxServer}:chat-bot-docker/"
if ($LASTEXITCODE -ne 0) { throw '모델 전송 실패' }

scp -P $sshPort .\data\processed\chunks.json "${linuxServer}:chat-bot-docker/data/processed/"
if ($LASTEXITCODE -ne 0) { throw '문서 조각 전송 실패' }

scp -P $sshPort .\data\index\documents.faiss .\data\index\metadata.json "${linuxServer}:chat-bot-docker/data/index/"
if ($LASTEXITCODE -ne 0) { throw '검색 인덱스 전송 실패' }
```

## 3. 서버에서 체크섬과 파일 확인

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && sha256sum -c chat-bot-gpu1-linux-amd64.tar.sha256'
if ($LASTEXITCODE -ne 0) { throw '서버에서 이미지 체크섬 검사 실패' }

ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && test -s compose.yaml && test -s compose.gpu.yaml && test -s models/Llama-3.2-3B-Instruct-Q4_K_M.gguf && test -s models/ko-sroberta-multitask/model.safetensors && test -s data/processed/chunks.json && test -s data/index/documents.faiss && test -s data/index/metadata.json'
if ($LASTEXITCODE -ne 0) { throw '서버의 모델, 검색 데이터 또는 Compose 파일이 누락됨' }
```

성공하면 같은 PowerShell 창에서 [Step 04](Docker-Step04.md)로 진행합니다.


## 2026-12-09 실행 기록

Ubuntu에 SSH로 접속해 프로젝트 폴더를 만들고 이동한 뒤 검색 데이터 하위 폴더를 만들었습니다. 위 PowerShell 명령은 같은 작업을 수행합니다. Windows에서 이미지와 설정 파일 네 개를 전송하고 서버에서 SHA-256 검사 결과 `OK`를 확인했습니다. 이어서 모델 폴더, 문서 조각, FAISS 인덱스와 메타데이터를 전송했습니다.
