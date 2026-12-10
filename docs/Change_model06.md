# 모델 교체 Step 06 — Ubuntu로 파일 복사 및 이미지 로드

[Step 05](Change_model05.md)의 PowerShell 창에서 진행합니다. 운영 서버의 `~/chat-bot-docker`에 새 파일을 추가합니다. 운영 중에 사용한 GGUF, 기존 인덱스, 기존 Compose 파일은 복구에도 사용합니다.

## 서버 문서 데이터 확인

```powershell
$localChunksHash = (Get-FileHash -LiteralPath (Join-Path $work 'data\processed\chunks.json') -Algorithm SHA256).Hash.ToLowerInvariant()
```

```powershell
$serverChunksOutput = ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && sha256sum data/processed/chunks.json'
if ($LASTEXITCODE -ne 0 -or ($serverChunksOutput -split '\s+')[0] -ne $localChunksHash) { throw '서버와 인덱스 생성에 사용한 chunks.json이 다릅니다. 서버의 문서 조각으로 Step 04를 다시 진행하세요.' }
```

해시가 다르면 서버의 문서 조각을 작업 복사본에 받아 인덱스를 다시 생성합니다. 아래 명령은 작업 복사본의 `chunks.json`을 갱신합니다.

```powershell
scp -P $sshPort "${linuxServer}:chat-bot-docker/data/processed/chunks.json" (Join-Path $work 'data\processed\chunks.json')
```

## 이미지, 모델, 새 검색 인덱스 전송

```powershell
Set-Location $deploy
```

```powershell
scp -P $sshPort $tarName "$tarName.sha256" .\compose.model.yaml .\compose.model-test.yaml "${linuxServer}:chat-bot-docker/"
```

```powershell
Set-Location $work
```

```powershell
scp -P $sshPort .\models\gemma-4-12b-it-Q4_K_M.gguf "${linuxServer}:chat-bot-docker/models/"
```

```powershell
scp -P $sshPort -r .\models\embeddinggemma-2 "${linuxServer}:chat-bot-docker/models/"
```

```powershell
scp -P $sshPort -r .\data\index\embeddinggemma-2 "${linuxServer}:chat-bot-docker/data/index/"
```

## Ubuntu에서 검증 및 로드

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && sha256sum -c chat-bot-backend-gemma4-12b-eg2-v1-linux-amd64.tar.sha256'
```

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && ls -lh models/gemma-4-12b-it-Q4_K_M.gguf models/embeddinggemma-2/model.safetensors data/index/embeddinggemma-2/{documents.faiss,metadata.json}'
```

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && docker image load --input chat-bot-backend-gemma4-12b-eg2-v1-linux-amd64.tar'
```

```powershell
ssh -p $sshPort $linuxServer "docker image inspect --format '{{.Os}}/{{.Architecture}}' chat-bot-backend:gemma4-12b-eg2-v1"
```

체크섬은 `OK`, 이미지 형식은 `linux/amd64`여야 합니다. [Step 07](Change_model07.md)에서 운영 중인 컨테이너와 분리해 새 백엔드를 시작합니다.
