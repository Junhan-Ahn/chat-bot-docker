
# Step02_detail — Llama 3.2 설치·컴파일·오류 해결 초보자 완전판

> 기존 [요약 Step02](step02-local-llama.md)는 변경하지 않았습니다. 기준: Windows PowerShell 5.1 / Python 3.11 / i5-14400 / 16GB RAM / GPU 없음. 모델은 Meta Llama 3.2 3B Instruct Q4_K_M GGUF.

## 1. 목표와 기초 용어

**목표**: `D:\AI-Chatbot\models\Llama-3.2-3B-Instruct-Q4_K_M.gguf`를 로컬 CPU에서 실행해 한국어 질문에 답하도록 한다.

- **LLM**: 질문에 답변을 생성하는 언어모델.
- **GGUF**: llama.cpp 계열에서 사용하는 모델 저장 형식.
- **Q4_K_M**: 메모리 사용량을 줄이기 위한 양자화 유형.
- **Llama 3.2 3B Instruct**: 미국 Meta의 약 30억 파라미터 지시응답 모델.
- **llama.cpp**: C/C++ 기반 모델 추론 엔진.
- **llama-cpp-python**: Python에서 llama.cpp 기능을 사용하는 라이브러리.
- **wheel**: Python 라이브러리 설치 파일. 호환되는 wheel이 없으면 소스 컴파일로 넘어갈 수 있다.
- **Visual Studio C++ Build Tools**: Windows 컴파일러를 제공하는 도구. 소스코드 편집기 VS Code와는 완전히 별개다.
- **nmake / cl / CMake**: C++ 프로젝트를 컴파일하는 데 사용하는 도구.
- **CPU 추론**: GPU 없이 i5 CPU에서 LLM을 실행하는 방법. 동시 사용자 40명 서비스를 위한 성능 검증이 된 것은 아니다.

## 2. Step01 완료 상태 확인

PowerShell 열기 → 입력:

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip --version
Test-Path .\models
```

Python 버전은 3.11이어야 한다. `Test-Path`에서 False라면:

```powershell
New-Item -ItemType Directory -Force .\models
```

## 3. GGUF 모델 파일 저장

파일명 **Llama-3.2-3B-Instruct-Q4_K_M.gguf**, 저장 위치 **D:\AI-Chatbot\models**. 신뢰할 수 있는 모델 배포처에서 해당 GGUF를 받으며, Meta Llama Community License 및 배포처 라이선스를 확인한다. 임의 URL을 공식 모델 다운로드 주소로 믿지 않는다.

파일 확인:

```powershell
cd D:\AI-Chatbot
Get-Item .\models\Llama-3.2-3B-Instruct-Q4_K_M.gguf |
    Select-Object FullName, Length
Get-FileHash .\models\Llama-3.2-3B-Instruct-Q4_K_M.gguf -Algorithm SHA256
```

실습 당시 파일 크기는 **2,019,377,440 bytes**였으나, 파일 크기만으로 무결성을 보장하지 않는다. 모델 원본은 GitHub에 업로드하지 않는다.

## 4. 첫 시도: llama.cpp EXE 충돌

Windows x64 CPU용 llama.cpp ZIP을 `tools\llama.cpp`에 해제해 CLI를 테스트했다. **지금 이 EXE를 다시 설치할 필요는 없으며 아래는 실제 실패 기록이다.**

```powershell
cd D:\AI-Chatbot
$cli = Get-ChildItem .\tools\llama.cpp -Recurse -Filter llama-cli.exe |
    Select-Object -First 1
& $cli.FullName --version
Write-Host "종료 코드: $LASTEXITCODE"
```

- `Get-ChildItem -Recurse`: 하위 폴더에서 `llama-cli.exe` 검색
- `&`: 프로그램 실행
- `$LASTEXITCODE`: 프로그램 종료 상태

실제 오류:

```text
종료 코드: -1073741819 (0xC0000005)
Windows Application Event ID 1000
Faulting application: llama-cli.exe
Faulting module: C:\Windows\SYSTEM32\MSVCP140.dll
DLL version: 14.36.32532.0
Exception offset: 0x0000000000012f58
```

`--version` 명령에서도 충돌했으므로 GGUF를 로딩하기 전 오류다. 이 정보만으로 DLL이 근본 원인이라고 단정할 수 없다. 인터넷에서 임의 DLL을 받아 시스템 폴더를 덮어쓰지 않는다. 프로젝트는 **Python 바인딩 소스 컴파일** 방식으로 전환했다.

## 5. pip 설치 실패와 원인

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install llama-cpp-python
```

실습에서 처음 최신 소스 패키지 `0.3.37`을 컴파일하려다 다음 오류가 발생:

```text
Running 'nmake' '-?' failed: no such file or directory
CMAKE_C_COMPILER not set
CMAKE_CXX_COMPILER not set
```

즉 Python 코드 문법 오류가 아니라 **Windows C/C++ 컴파일러 부재**였다. `0.3.16` CPU wheel 경로도 해당 환경에서 소스 빌드로 전환되어 실패했다.

## 6. 관리자 PowerShell에서 Visual Studio 2022 C++ Build Tools 설치

시작 메뉴 → PowerShell 검색 → 오른쪽 클릭 → **관리자 권한으로 실행**. 또는:

```powershell
Start-Process powershell -Verb RunAs
```

관리자 여부 검사:

```powershell
([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)
```

`True`가 나오면 관리자다.

**실제 재현 가능한 설치 명령**:

```powershell
winget install --id Microsoft.VisualStudio.2022.BuildTools --exact --source winget --accept-source-agreements --accept-package-agreements --override "--passive --wait --norestart --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"
```

옵션: `--source winget`는 패키지 소스 고정, `--override`는 Visual Studio 설치 관리자에 옵션 전달, `Microsoft.VisualStudio.Workload.VCTools`는 C++ 개발 워크로드, `--includeRecommended`는 권장 구성요소 포함.

### 6-1. msstore 인증서 오류 해결

초기 설치 과정에서 소스를 명시하지 않아 다음 오류가 나왔다.

```text
Failed when searching source: msstore
0x8a15005e : The server certificate did not match any of the expected values.
The following packages were found among the working sources:
Visual Studio BuildTools 2022 ... Source winget
```

따라서 `--source winget`을 추가하여 Microsoft Store 조회를 피했다. 이후 Python 컴파일이 성공해 필요한 도구가 준비됐음을 확인했지만 설치 관리자 전체 로그는 따로 확보되지 않았다.

## 7. 컴파일러 설치 검사

PowerShell에서:

```powershell
$vswhere = Join-Path ([Environment]::GetFolderPath("ProgramFilesX86")) "Microsoft Visual Studio\Installer\vswhere.exe"

$vsPath = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath

Write-Host "설치 위치: $vsPath"
Test-Path "$vsPath\VC\Auxiliary\Build\vcvars64.bat"
```

결과 `True`가 필요하다. False면 Visual Studio Installer에서 C++ 워크로드 설치 상태를 확인한다.

### 7-1. PowerShell 창에 C++ 컴파일 환경 설정

`vcvars64.bat`는 CMD용 배치 파일이다. 그 내부 환경변수를 현재 PowerShell에 반영한다.

```powershell
$vcvars = Join-Path $vsPath "VC\Auxiliary\Build\vcvars64.bat"

cmd /c ('"' + $vcvars + '" >nul && set') |
    ForEach-Object {
        if ($_ -match '^([^=]+)=(.*)$') {
            [Environment]::SetEnvironmentVariable(
                $matches[1], $matches[2], "Process"
            )
        }
    }

cl
nmake /?
```

`cl`, `nmake`가 각각 컴파일러 버전/도움말을 출력하면 정상이다. 실패한다면 `vcvars64.bat` 존재와 PowerShell의 현재 PATH 환경을 확인한다.

## 8. llama-cpp-python==0.3.16 CPU 소스 빌드

**컴파일러를 설정한 같은 PowerShell 창**에서:

```powershell
cd D:\AI-Chatbot

$env:CMAKE_GENERATOR = "NMake Makefiles"
$env:CMAKE_ARGS = "-DGGML_CUDA=OFF"

.\.venv\Scripts\python.exe -m pip install --no-cache-dir --no-binary llama-cpp-python "llama-cpp-python==0.3.16"
```

- `NMake Makefiles`: NMake 컴파일러 사용.
- `GGML_CUDA=OFF`: CUDA GPU 기능 끔.
- `--no-binary llama-cpp-python`: 해당 패키지 소스 빌드.
- `--no-cache-dir`: 설치 캐시 사용 안 함.
- `==0.3.16`: 실제 성공 버전 고정.

당시 성공 로그:

```text
Building wheel for llama-cpp-python (pyproject.toml) ... done
Created wheel for llama-cpp-python:
  llama_cpp_python-0.3.16-cp311-cp311-win_amd64.whl
Successfully built llama-cpp-python
Successfully installed ... llama-cpp-python-0.3.16 ...
```

이 명령은 **실제 성공 로그를 근거로 정리한 재현 절차**이고, 당시 마지막으로 사용자가 실행한 명령 전체와 완전히 동일한지까지 확인된 것은 아니다.

## 9. 라이브러리 import 검사

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe -m pip show llama-cpp-python
.\.venv\Scripts\python.exe -c "from llama_cpp import Llama; print('LLAMA_CPP_OK')"
```

`LLAMA_CPP_OK`가 나오면 Python이 라이브러리를 찾는다.

## 10. 실제 한국어 모델 추론 코드

현재 GitHub 소스: [app/test_llama.py](../app/test_llama.py).

VS Code에서 `D:\AI-Chatbot\app\test_llama.py`를 만들고 다음을 복사, **Ctrl+S** 저장:

```python
from llama_cpp import Llama

MODEL_PATH = r"D:\AI-Chatbot\models\Llama-3.2-3B-Instruct-Q4_K_M.gguf"

llm = Llama(
    model_path=MODEL_PATH,
    n_ctx=2048,
    n_threads=8,
    n_gpu_layers=0,
    verbose=False,
)

result = llm.create_chat_completion(
    messages=[
        {"role": "system", "content": "당신은 한국어로 답변하는 지역난방 전문가입니다."},
        {"role": "user", "content": "지역난방의 원리를 3문장으로 설명해줘."},
    ],
    max_tokens=200,
    temperature=0.2,
)

print(result["choices"][0]["message"]["content"])
```

실행:

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe .\app\test_llama.py
```

`n_ctx=2048`: 입력/출력 문맥 길이, `n_threads=8`: CPU 추론 스레드, `n_gpu_layers=0`: GPU 사용 안 함, `max_tokens=200`: 출력 토큰 제한, `temperature=0.2`: 생성 다양성 조절. 정상이라면 지역난방 설명이 한국어로 출력된다.

## 11. 실패할 때 볼 것

| 현상 | 확인 |
|---|---|
| `No module named llama_cpp` | `pip show llama-cpp-python`을 가상환경 Python으로 실행했는지 |
| `model file does not exist` | `Get-ChildItem .\models -Filter *.gguf` |
| `nmake` 오류 | Build Tools 설치/환경변수/같은 PowerShell 창 여부 |
| `CMAKE_C_COMPILER not set` | `cl`, `nmake /?` 검사 |
| Windows llama-cli 충돌 | Python 패키지로 우회하여 테스트 |
| 메모리 부족·느림 | 다른 앱 종료, 문맥 길이와 RAM 점검 |
| 영어/한자 섞임 | Step 03의 프롬프트 개선. 모델 특성상 완전히 방지되지는 않음 |

**완료 판정**: GGUF 존재, Python import 성공, 실제 Llama 한국어 답변. Step 03에서 서버를 통한 Llama 한국어 응답이 성공해 이 기본 추론 경로도 확인되었다.

**다음 문서**: [Step03_detail.md](Step03_detail.md).
