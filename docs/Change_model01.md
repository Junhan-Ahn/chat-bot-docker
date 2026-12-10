# 모델 교체 Step 01 — 기존 배포 확인과 작업 폴더 준비

목표는 답변 생성 모델을 Gemma 4 12B IT Q4_K_M으로 바꾸고, 문서와 질문 임베딩을 EmbeddingGemma 2 텍스트 전용으로 교체하는 것입니다. **답변 생성은 Ubuntu의 L4 GPU 1번, 질문 임베딩과 인덱스 생성은 CPU**에서 실행합니다.

Windows PowerShell에서 빌드하고 Ubuntu로 전송합니다. 기존 챗봇은 운영 포트 `18080`에서 계속 실행합니다. 새 챗봇은 서버의 `~/chat-bot-gemma-docker`에 별도로 배포하고 새 프런트엔드 포트는 `18081`, 내부 백엔드 포트는 `18001`을 사용합니다. 예상 시간은 첫 비교와 확인까지 약 2~4시간입니다.

| 단계 | 완료 조건 |
| --- | --- |
| Step 01 | 현재 서버와 Windows Docker를 확인하고 별도 작업 폴더를 준비 |
| [Step 02](Change_model02.md) | 새 GGUF와 임베딩 모델 파일을 내려받아 확인 |
| [Step 03](Change_model03.md) | 작업 복사본에 백엔드 변경 적용 |
| [Step 04](Change_model04.md) | CPU에서 새 FAISS 인덱스 생성 및 검색 비교 |
| [Step 05](Change_model05.md) | 새 GPU 백엔드 이미지 빌드 및 tar 저장 |
| [Step 06](Change_model06.md) | Ubuntu의 새 디렉터리에 이미지·모델·인덱스 전송 및 로드 |
| [Step 07](Change_model07.md) | 별도 Compose 프로젝트에서 GPU·질문·출처 검증 |
| [Step 08](Change_model08.md) | 새 프런트엔드 공개와 기존 서비스 동시 운영 확인 |

## Windows에서 엔진 확인

```powershell
docker --context desktop-linux info --format '{{.OSType}}/{{.Architecture}}'
```

Windows Docker Desktop의 Linux 엔진에 연결되어 `linux`가 표시되면 진행합니다.

## Ubuntu에서 기존 상태 확인

같은 Windows PowerShell 창에서 SSH 정보를 입력합니다. 다음 단계에서도 이 창과 변수를 사용합니다.

```powershell
$linuxServer = Read-Host 'SSH 계정@서버'
$sshPort = Read-Host 'SSH 포트 (기본 22)'
if (-not $sshPort) { $sshPort = '22' }
```

```powershell
ssh -p $sshPort $linuxServer 'docker ps'
```

```powershell
ssh -p $sshPort $linuxServer 'nvidia-smi -i 1'
```

```powershell
ssh -p $sshPort $linuxServer 'cd ~/chat-bot-docker && df -h .'
```

기존 챗봇 컨테이너 두 개가 `healthy`인지 확인하고, 백엔드 이미지 태그와 GPU 1번의 여유 메모리를 기록합니다. 기준 운영 이미지는 `chat-bot-backend:gpu1`입니다.

## 별도 작업 복사본 준비

```powershell
$work = 'D:\chat-bot-docker-change-model'
$deploy = 'D:\chat-bot-model-deploy'
if (Test-Path -LiteralPath $work) { throw '작업 폴더가 이미 있습니다. 내용을 확인한 뒤 빈 경로를 지정하세요.' }
```

```powershell
git clone --branch main --config core.autocrlf=false https://github.com/Junhan-Ahn/chat-bot-docker.git $work
```

```powershell
Set-Location $work
```

```powershell
git status --short
```

```powershell
New-Item -ItemType Directory -Force -Path '.\models','.\data\processed',$deploy | Out-Null
```

```powershell
Copy-Item -LiteralPath 'D:\chat-bot-docker\data\processed\chunks.json' -Destination '.\data\processed\chunks.json'
```

복사한 문서 조각은 새 검색 인덱스를 만들 때 사용합니다. 새 모델은 [Step 02](Change_model02.md)에서 받습니다.

## 사전 점검 결과

- Windows Docker Desktop 엔진에서 `linux/x86_64`를 확인했습니다.
- Ubuntu에서 기존 프런트엔드와 백엔드가 `healthy`였고, 호스트 GPU 1번이 NVIDIA L4임을 확인했습니다.
- 서버의 `/home` 사용 가능 공간은 사전 점검에서 219 GB였습니다.
- 최종 공개 포트와 기존 챗봇 동시 운영 결과는 [Step 08](Change_model08.md#최종-운영-확인-결과)에 기록했습니다.
