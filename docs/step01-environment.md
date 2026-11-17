# Step 01 — Windows 개발환경 및 GitHub 준비

> 기록일: 2026-11-17. 프로젝트는 서울에너지공사 내부용 RAG 챗봇을 목표로 하는 **교육용 로컬 POC**입니다. 실제 PC에서 Step 01 환경 구성이 완료되었다는 사용자 보고를 기준으로 작성했으며, 각 도구의 세부 설치 버전은 재검증이 필요합니다.

## 개발 PC 및 원칙

| 항목 | 환경 |
|---|---|
| 운영체제 | Windows 64비트 / PowerShell |
| CPU | Intel Core i5-14400 |
| 메모리 | 16GB |
| GPU | 없음 (CPU 추론) |
| Python | 3.11, 가상환경 사용 |
| 프로젝트 경로 | `D:\AI-Chatbot` |
| Git 원격 저장소 | `https://github.com/Junhan-Ahn/chat-bot` (private) |
| 향후 배포 후보 | NVIDIA L4 24GB GPU |

구성 원칙: **국산 기술 우선, 미국산 차선, 중국산 제외**. 현재 학습용 LLM으로 미국 Meta의 Llama 3.2 3B Instruct를 선택했습니다. 회사 내부 문서와 GGUF 모델 파일은 Git에 올리지 않습니다.

## 1. 기본 도구 확인

PowerShell에서 다음 명령을 각각 실행합니다.

```powershell
git --version
py -3.11 --version
code --version
```

설치되지 않은 프로그램은 Windows용 Git, Python 3.11, Visual Studio Code 공식 배포처에서 설치합니다. VS Code에서 Python 확장을 설치하고 프로젝트 폴더를 엽니다.

## 2. 작업 폴더 및 Python 가상환경

```powershell
New-Item -ItemType Directory -Force D:\AI-Chatbot
Set-Location D:\AI-Chatbot

py -3.11 -m venv .venv
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip --version

"app", "data", "docs", "models", "scripts", "slides", "tests", "tools" |
    ForEach-Object {
        New-Item -ItemType Directory -Force -Path $_ | Out-Null
    }
```

가상환경 활성화 정책을 변경하지 않아도, 위와 같이 `.venv\Scripts\python.exe`의 절대/상대 경로를 사용하면 됩니다.

## 3. 기본 디렉터리

```text
D:\AI-Chatbot\
├── .venv\           # 로컬 파이썬 가상환경 (Git 제외)
├── app\             # 챗봇 애플리케이션
├── data\            # 테스트/사내 데이터 (Git 제외)
├── docs\            # 단계별 학습 문서
├── models\          # GGUF 모델 파일 (Git 제외)
├── scripts\         # 설치/운영 도구
├── slides\          # 교육 자료
├── tests\           # 테스트 코드
├── tools\           # llama.cpp 실행 파일/빌드 도구 (Git 제외)
├── .gitignore
├── README.md
└── requirements.txt
```

Git은 빈 디렉터리를 보존하지 않습니다. 필요하면 민감 정보가 없는 디렉터리에 `.gitkeep`를 추가합니다.

## 4. Git 초기화 및 원격 연결

**로컬 폴더가 이미 Git 저장소라면 `git init`을 반복할 필요가 없습니다.** 기존 원격을 먼저 확인하세요.

```powershell
cd D:\AI-Chatbot
git status
git remote -v
```

아직 초기화되지 않은 새 폴더라면:

```powershell
git init -b main
git remote add origin https://github.com/Junhan-Ahn/chat-bot.git
```

기존 저장소인데 원격 URL만 잘못된 경우:

```powershell
git remote set-url origin https://github.com/Junhan-Ahn/chat-bot.git
```

처음부터 GitHub의 파일을 로컬에 반영할 때는 **로컬 변경사항을 확인한 뒤** `git fetch origin` 및 정상 병합/동기화 절차를 진행합니다. 강제 push/강제 reset은 사용하지 않습니다.

## 5. .gitignore 보안 권장사항

```gitignore
.venv/
__pycache__/
*.py[cod]
.env
.env.*
!.env.example
models/
data/
tools/
*.gguf
*.db
*.sqlite*
.vscode/
```

실제 배포 시에는 사내 기밀 문서, 로그, API 키, 자격 증명, 모델 가중치 및 개인 정보가 저장소에 올라가지 않는지 추가 검토합니다. 모델 사용 시 Meta Llama 라이선스 조건도 확인합니다.

## Step 01 완료 기준

- Python 3.11 가상환경이 `D:\AI-Chatbot\.venv`에 존재
- 프로젝트 폴더 및 GitHub 저장소 구성
- GitHub 원격: `Junhan-Ahn/chat-bot`
- 실습 데이터/모델/가상환경이 Git에서 제외되도록 설정

**실행상태:** 사용자가 Step 01 완료를 보고함. 위 문서는 다른 PC에서 재현 가능한 절차를 정리한 것이며, 명령 전체를 현 세션에서 다시 실행한 결과는 아닙니다.

다음 문서: [Step 02](step02-local-llama.md)
