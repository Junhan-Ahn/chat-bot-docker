
# Step01_detail — Windows·Python·Git·VS Code 초보자용 실습 완전판

> 대상: 컴퓨터 개발환경 설치 경험이 없는 사용자. 기준 PC: Windows, Intel i5-14400, RAM 16GB, GPU 없음. 프로젝트 위치: `D:\AI-Chatbot`. GitHub: `Junhan-Ahn/chat-bot`. 기존 [Step 01 요약 문서](step01-environment.md)는 **변경하지 않았다**.
>
> **사용법**: 아래 `powershell` 코드 블록 안 내용만 PowerShell에 붙여넣는다. 화면의 `PS C:\Users\...>` 프롬프트는 명령어가 아니다. 한 줄 입력 후 Enter를 누른다. 여러 줄에서는 역따옴표를 포함해 붙여 넣는다.

## 1. 프로그램과 용어부터 익히기

- **PowerShell**: Windows에서 명령어를 입력하는 프로그램. 설치/실행/오류 진단을 담당.
- **Python 3.11**: 챗봇 개발에 사용할 프로그래밍 언어. 여러 Python 버전이 설치되어도 3.11을 명확하게 선택한다.
- **pip**: Python 라이브러리를 설치하는 명령.
- **Git**: 내가 수정한 코드를 버전별로 기록하는 도구.
- **GitHub**: 인터넷의 코드 저장소. 프로젝트의 소스코드와 설명서를 저장하지만 회사 문서, 모델, 비밀번호는 저장하지 않는다.
- **Visual Studio Code**: 소스코드를 편집하는 앱. 나중에 설치할 **Visual Studio C++ Build Tools**와 다르다.
- **가상환경(.venv)**: 이 프로젝트만의 독립된 Python 패키지 보관 장소.
- **PATH**: Windows가 명령어에 해당하는 실행 파일을 찾는 경로 목록. 프로그램 설치 후 새 PowerShell 창을 열어야 바뀐 PATH가 반영될 수 있다.

## 2. PowerShell 여는 방법

1. 키보드 Windows 키를 누른다.
2. `PowerShell` 검색.
3. **Windows PowerShell** 클릭. 시작 화면에 `PS C:\Users\...` 같은 문구가 보이면 정상.
4. 관리자 권한이 필요한 설치에서만 오른쪽 클릭 → **관리자 권한으로 실행**.
5. 현재 폴더를 확인한다.

```powershell
Get-Location
$PSVersionTable.PSVersion
```

실습은 Windows PowerShell **5.1**을 기준으로 진행했다. 별도 PowerShell 7도 존재할 수 있지만 한글 HTTP 응답 처리 방식이 다를 수 있다.

## 3. Windows 패키지 관리자인 winget 확인

```powershell
winget --version
```

버전이 출력되면 준비 완료. 명령어를 못 찾으면 Windows 업데이트나 **App Installer** 설치를 확인한다.

## 4. Python 3.11 설치

```powershell
winget install --id Python.Python.3.11 -e
```

Microsoft Store 쪽 연결 문제를 피하기 위해 설치 소스를 명시할 수 있다.

```powershell
winget install --id Python.Python.3.11 -e --source winget
```

명령의 뜻: `winget install`은 설치, `--id`는 정확한 프로그램 ID, `-e`는 정확한 ID만 일치, `--source winget`은 winget 저장소로 한정.

설치가 끝나면 PowerShell 창을 **닫고 다시 열어서** 확인한다.

```powershell
py -3.11 --version
py -0p
python --version
```

**핵심 확인**: `py -3.11 --version`은 `Python 3.11.x`가 나와야 한다. 다른 Python이 동시에 있을 수 있으므로 `python --version` 결과만으로 판단하지 않는다.

## 5. Git 설치

```powershell
winget install --id Git.Git -e
```

설치 소스를 명시한 대안:

```powershell
winget install --id Git.Git -e --source winget
```

설치 후 새 PowerShell 창에서:

```powershell
git --version
```

`git version 2.x...` 형태가 나오면 설치 성공. 숫자는 버전마다 다르다.

## 6. Visual Studio Code 설치

이전 안내에 나온 아래 두 가지는 **같은 프로그램**을 설치한다. 하나만 실행하면 된다.

```powershell
winget install --id Microsoft.VisualStudioCode -e
```

또는 소스를 명시하여:

```powershell
winget install --id Microsoft.VisualStudioCode -e --source winget
```

설치 확인:

```powershell
code --version
```

찾을 수 없다는 오류가 나면 PowerShell을 새로 연다. 시작 메뉴에서 VS Code 자체가 실행되는지도 확인한다.

## 7. winget 설치 오류

실제 프로젝트에서 나중에 C++ Build Tools 설치 시 `msstore` 인증서 관련 오류가 있었다.

```text
Failed when searching source: msstore
0x8a15005e : The server certificate did not match any of the expected values.
```

**조치**: 가능하면 `--source winget`을 붙여 Microsoft Store 소스 조회를 피한다. 프로그램이 이미 설치되었다는 메시지가 나오면 다시 설치하지 말고 `--version`으로 검증한다. 관리자 권한 오류가 나오면 PowerShell을 관리자 권한으로 열어 해당 설치 작업을 반복한다.

## 8. 프로젝트 폴더 생성

먼저 D: 드라이브가 실제 있는지 확인:

```powershell
Get-PSDrive -PSProvider FileSystem
```

출력에 `D`가 있다면 아래를 수행:

```powershell
New-Item -ItemType Directory -Force D:\AI-Chatbot
Set-Location D:\AI-Chatbot
Get-Location
```

`New-Item`은 만들기, `-Force`는 이미 폴더가 있어도 사용, `Set-Location` 또는 `cd`는 이동, `Get-Location`은 위치 보기.

추가 하위 폴더 생성:

```powershell
"app", "data", "docs", "models", "scripts", "slides", "tests", "tools" |
    ForEach-Object {
        New-Item -ItemType Directory -Force -Path $_ | Out-Null
    }

New-Item -ItemType Directory -Force .\data\raw
New-Item -ItemType Directory -Force .\data\processed
Get-ChildItem
```

프로젝트 구조:

```text
D:\AI-Chatbot
  .venv\                 파이썬 가상환경 (Git에 올리지 않음)
  app\                   챗봇 프로그램
  data\raw\              HWP 원본 문서 (업로드 금지)
  data\processed\        추출 JSON과 검색 조항 (업로드 금지)
  docs\                  설치·실습 가이드
  models\                GGUF 모델 파일 (업로드 금지)
  scripts\               작업 자동화 코드
  tests\                 테스트 코드
  slides\                교육자료
  tools\                 llama.cpp 등 외부 바이너리 (업로드 금지)
  README.md
  requirements.txt
  .gitignore
```

빈 폴더는 GitHub에 저절로 표시되지 않는다. 새 PC라면 필요에 따라 직접 만든다.

## 9. Python 가상환경 생성

```powershell
cd D:\AI-Chatbot
py -3.11 -m venv .venv
```

검증:

```powershell
Test-Path .\.venv\Scripts\python.exe
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip --version
```

첫 번째는 `True`, 두 번째는 Python 3.11.x, 세 번째는 pip 버전이 나오는 것이 정상.

pip 최신화:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
```

**매번 가상환경을 활성화할 필요는 없다.** 이 프로젝트는 `.\.venv\Scripts\python.exe`를 직접 호출한다. PowerShell `Activate.ps1` 실행 정책 오류를 피할 수 있다.

## 10. VS Code 열기와 Python 환경 연결

1. VS Code 시작.
2. 메뉴 **File → Open Folder**.
3. `D:\AI-Chatbot`을 찾아 선택.
4. 왼쪽 Explorer에 `app`, `docs` 폴더가 보이는지 확인.
5. Extensions 탭에서 Microsoft의 **Python** 확장 설치.
6. `Ctrl+Shift+P` → **Python: Select Interpreter** 검색.
7. `D:\AI-Chatbot\.venv\Scripts\python.exe` 선택.
8. **Terminal → New Terminal**로 VS Code 안에 PowerShell을 열 수 있다.
9. 새 Python 파일은 `app` 폴더에서 New File → 이름 입력 → 코드 붙여넣기 → `Ctrl+S` 저장.

**주의**: 설명서의 ```python 같은 Markdown 표시를 Python 파일에 붙여 넣지 않는다. 코드 내용만 저장한다.

## 11. Git 개념과 GitHub 연결

- `git status`: 로컬 변경 상태 확인.
- `git init`: 새 Git 저장소 생성.
- `git add`: 저장할 파일 선택.
- `git commit`: 변경 내용 기록.
- `git remote`: GitHub 같은 원격 저장소 주소.
- `git push`: 로컬 기록을 원격으로 전송.
- `git pull`: 원격 기록을 로컬에 가져와 통합.
- `main` / `master`: 브랜치 이름.

현재 폴더에 Git 기록이 있는지 먼저 확인:

```powershell
cd D:\AI-Chatbot
git status
git branch -vv
git remote -v
```

**새 프로젝트 폴더에서만** Git 초기화:

```powershell
git init -b main
git remote add origin https://github.com/Junhan-Ahn/chat-bot.git
```

기존 저장소에 `origin`이 이미 있으면 `remote add`는 오류가 난다. 주소만 변경하려면:

```powershell
git remote set-url origin https://github.com/Junhan-Ahn/chat-bot.git
```

### 11-1. 이 프로젝트에서 실제 있었던 Git 인증·브랜치 문제

당시 로컬 Git 브랜치는 `master`였고, GitHub는 `main`이었다. 사용자는 로컬 커밋 `372e3b5 Step02 Test`가 있고 원격이 없는 상태도 확인했다. HTTPS 인증 단계에서는 `Invalid username or token` 오류가 있었다. **GitHub 웹 브라우저 로그인과 Windows Git 인증은 다르다.** 일반 계정 비밀번호로 git push가 되지 않는다.

브랜치를 강제로 바꾸거나 `git reset --hard`, `git push --force`를 사용하면 로컬 작업을 잃을 수 있다. 먼저 다음을 확인:

```powershell
git status
git branch -vv
git log --oneline -5
git remote -v
git fetch origin
git branch -a
```

원격/로컬 이력이 별도로 생성되어 있다면 **자동 병합을 추측하지 않는다**. 백업하고 GitHub의 저장소를 **별도 폴더**에 복제하는 것이 초보자에게 안전하다.

```powershell
cd D:\
git clone https://github.com/Junhan-Ahn/chat-bot.git AI-Chatbot-from-GitHub
```

이렇게 하면 기존 `D:\AI-Chatbot`을 덮어쓰지 않는다. 비공개 GitHub 저장소이므로 연결 계정 인증이 필요하다. Git Credential Manager의 브라우저 인증 등을 이용한다. 토큰이나 비밀번호는 채팅, 코드, 문서에 기록하지 않는다.

**중요**: ChatGPT가 GitHub에 코드를 올려도 사용자의 로컬 `D:\AI-Chatbot` 폴더는 자동으로 갱신되지 않는다.

## 12. .gitignore: 회사 문서 업로드 방지

현재 저장소에는 이미 `.gitignore`가 있다. 확인:

```powershell
Get-Content .gitignore
```

핵심 규칙 예시:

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
*.sqlite
*.sqlite3
.vscode/
```

사내 문서 원본, 직원 정보, 추출한 JSON, AI 모델, 비밀번호, 토큰을 GitHub에 올리지 않는다. `.gitignore`는 **이미 Git에서 추적 중인 파일**을 자동으로 제거하지 않는다는 점도 알아둔다.

## 13. 전체 설치 확인 명령어

```powershell
winget --version
py -3.11 --version
git --version
code --version
cd D:\AI-Chatbot
Test-Path .\.venv\Scripts\python.exe
.\.venv\Scripts\python.exe --version
git status
git remote -v
```

통과 기준: Python 3.11, Git, VS Code, 가상환경, 작업 폴더가 준비되어 있다. 아직 Llama 모델은 Step 02에서 설치한다.

**다음 문서**: [Step02_detail.md](Step02_detail.md).
