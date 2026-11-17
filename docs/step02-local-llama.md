# Step 02 — CPU에서 Llama GGUF 실행 + Visual Studio C++ Build Tools 설치

> 2026-11-17 작업 기록. **확인된 성공:** `llama-cpp-python 0.3.16` Windows/Python 3.11 wheel 로컬 빌드 및 설치 완료. **아직 미확인:** Python import, GGUF 모델 로딩 및 한국어 응답 생성. 빌드 성공만으로 추론 성공이라고 판단하지 않습니다.

## 목표 및 환경

- OS: Windows PowerShell, Python 3.11, Intel Core i5-14400, RAM 16GB, GPU 없음
- 모델: **Meta Llama 3.2 3B Instruct Q4_K_M (GGUF)**
- 모델 경로: `D:\AI-Chatbot\models\Llama-3.2-3B-Instruct-Q4_K_M.gguf`
- 현재 사용 라이브러리: `llama-cpp-python==0.3.16` (CPU 로컬 컴파일)
- 모델은 약 2.0GB GGUF 파일. GitHub에 업로드하지 않습니다.
- 향후 GPU 배포 환경: NVIDIA L4 24GB

## 1. 모델 파일 확인

GGUF 모델은 미리 `D:\AI-Chatbot\models`에 다운로드해 둡니다. 이 프로젝트에서는 Llama 3.2 3B Instruct GGUF Q4_K_M를 사용했습니다. 모델 배포처의 라이선스와 체크섬을 확인하세요.

```powershell
cd D:\AI-Chatbot
Get-Item .\models\Llama-3.2-3B-Instruct-Q4_K_M.gguf |
    Select-Object FullName, Length
```

실습 PC에서 관찰된 파일 크기: `2,019,377,440` bytes. 이는 단순 존재/크기 확인이며 파일 무결성 검증은 아닙니다.

## 2. 처음 시도한 llama.cpp EXE 실행 및 실패

Windows x64 CPU용 `llama.cpp` 압축 파일을 받아 `tools\llama.cpp`에 풀고 다음을 실행했습니다.

```powershell
cd D:\AI-Chatbot
$cli = Get-ChildItem .\tools\llama.cpp -Recurse -Filter llama-cli.exe |
    Select-Object -First 1
& $cli.FullName --version
Write-Host "종료 코드: $LASTEXITCODE"
```

관찰된 오류:

```text
종료 코드: -1073741819  (0xC0000005: Access Violation)
Windows Application 이벤트 ID 1000
Faulting application: llama-cli.exe
Faulting module: C:\Windows\SYSTEM32\MSVCP140.dll
DLL version: 14.36.32532.0
Exception offset: 0x0000000000012f58
```

여러 번 동일 오류가 발생했습니다. `--version`에서도 충돌하므로 **GGUF 로드 이전**에 오류가 납니다. 특정 DLL이나 빌드가 실제 근본 원인이라고 단정할 수는 없습니다. 기존 EXE/빌드를 사용하지 않고 Python 바인딩 빌드 방식으로 전환했습니다.

## 3. 첫 번째 pip 설치 실패 — C++ 빌드 도구 부재

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install llama-cpp-python
```

최신 소스 패키지(`0.3.37`)를 내려받았지만 설치 실패:

```text
Running 'nmake' '-?' failed: no such file or directory
CMAKE_C_COMPILER not set
CMAKE_CXX_COMPILER not set
```

이후 `0.3.16` CPU wheel 인덱스를 사용한 설치 시도에서도 소스 빌드로 전환되어 동일 오류가 발생했습니다. 해당 환경에서는 호환 바이너리 wheel을 pip가 선택하지 못했던 것입니다.

## 4. Microsoft Visual Studio C++ Build Tools 설치 — PowerShell

**관리자 PowerShell**을 실행합니다.

```powershell
Start-Process powershell -Verb RunAs
```

관리자 PowerShell에서 확인:

```powershell
([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)
```

Visual Studio 전체 IDE가 아닌 **Build Tools 2022의 C++ 개발 워크로드**를 설치합니다.

```powershell
winget install `
    --id Microsoft.VisualStudio.2022.BuildTools `
    --exact `
    --source winget `
    --accept-source-agreements `
    --accept-package-agreements `
    --override "--passive --wait --norestart --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"
```

### 설치 과정의 인증서 오류와 조치

처음에 `--source winget` 없이 실행했을 때:

```text
Failed when searching source: msstore
0x8a15005e : The server certificate did not match any of the expected values.
The following packages were found among the working sources:
Visual Studio BuildTools 2022 ... Source winget
```

`--source winget`을 명시해 Microsoft Store 소스 질의를 제외하도록 명령을 수정했습니다. 이후 실제 라이브러리 빌드/설치가 성공했으므로 필요한 컴파일 환경이 준비된 상태로 진행되었습니다. 다만 installer 완료 로그 자체는 공유되지 않았습니다.

## 5. Build Tools 설치 및 컴파일러 확인

```powershell
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"

$vsPath = & $vswhere -latest `
    -products * `
    -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 `
    -property installationPath

Write-Host "설치 위치: $vsPath"
Test-Path "$vsPath\VC\Auxiliary\Build\vcvars64.bat"
```

마지막 출력은 `True`여야 합니다.

Visual Studio Developer Command Prompt를 사용하는 대신 일반 PowerShell에서 빌드 환경을 가져오는 방법:

```powershell
$vcvars = Join-Path $vsPath "VC\Auxiliary\Build\vcvars64.bat"
cmd /c "`"$vcvars`" >nul && set" |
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

`cl` 및 `nmake` 도움말이 출력되는지 확인합니다.

## 6. C++ 컴파일러로 llama-cpp-python 설치

재현 가능한 버전 고정 명령:

```powershell
cd D:\AI-Chatbot

$env:CMAKE_GENERATOR = "NMake Makefiles"
$env:CMAKE_ARGS = "-DGGML_CUDA=OFF"

.\.venv\Scripts\python.exe -m pip install `
    --no-cache-dir `
    --no-binary llama-cpp-python `
    "llama-cpp-python==0.3.16"
```

**실제 성공 로그에서 확인된 버전은 `0.3.16`** 입니다. 위 명령은 동등한 CPU 소스 빌드 재현용으로 정리한 명령입니다. 사용자가 마지막에 실행한 정확한 명령줄 전부는 공유되지 않았으므로 그대로 재실행되었다고 단정하지 않습니다.

성공 로그:

```text
Building wheel for llama-cpp-python (pyproject.toml) ... done
Created wheel for llama-cpp-python:
  llama_cpp_python-0.3.16-cp311-cp311-win_amd64.whl
Successfully built llama-cpp-python
Successfully installed ... llama-cpp-python-0.3.16 ...
```

## 7. Python import 확인 (실행 검증 대기)

```powershell
cd D:\AI-Chatbot
.\.venv\Scripts\python.exe -c "from llama_cpp import Llama; print('LLAMA_CPP_OK')"
```

예상 출력: `LLAMA_CPP_OK`. 아직 사용자 실행 로그를 받지 못했습니다.

## 8. 로컬 GGUF 모델로 한국어 응답 검증 (실행 검증 대기)

`app/test_llama.py` 파일을 생성합니다.

```python
from llama_cpp import Llama

llm = Llama(
    model_path=r"D:\AI-Chatbot\models\Llama-3.2-3B-Instruct-Q4_K_M.gguf",
    n_ctx=2048,
    n_threads=8,
    n_gpu_layers=0,
    verbose=False,
)

result = llm.create_chat_completion(
    messages=[
        {"role": "system", "content": "당신은 한국어로 답변하는 지역난방 전문가입니다."},
        {"role": "user", "content": "지역난방의 원리를 3문장으로 설명해줘."}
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

한국어 답변이 출력되면 **Step 02 추론 동작 확인**으로 상태를 변경할 수 있습니다.

## 진행상태 요약

| 검사 | 상태 |
|---|---|
| GGUF 파일 존재 및 크기 | 확인 |
| 기존 Windows `llama-cli.exe --version` | 실패: 0xC0000005 |
| C++ Build Tools 기반 컴파일 | 성공 (wheel 생성 확인) |
| `llama-cpp-python 0.3.16` 설치 | **성공** |
| `from llama_cpp import Llama` | 미확인 |
| 로컬 한국어 추론 | 미확인 |

**다음 단계:** Python import 및 GGUF 한국어 응답 확인 → Step 03 로컬 API 구성.
