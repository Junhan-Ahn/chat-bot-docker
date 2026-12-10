# 모델 교체 Step 02 — Gemma 4와 EmbeddingGemma 2 다운로드

[Step 01](Change_model01.md)의 작업 폴더에서 Windows PowerShell로 실행합니다. Gemma 4 모델 파일은 약 **7.12 GB**, EmbeddingGemma 2 체크포인트는 약 **1.53 GB**입니다. 임베딩 실행 시에는 체크포인트에서 텍스트에 필요한 모듈을 로드합니다. [Gemma 4 GGUF 파일](https://huggingface.co/unsloth/gemma-4-12b-it-GGUF/blob/main/gemma-4-12b-it-Q4_K_M.gguf) · [EmbeddingGemma 2 파일](https://huggingface.co/google/embeddinggemma-2/tree/main)

## 로컬 작업용 Python 준비

```powershell
Set-Location $work
```

```powershell
& 'D:\chat-bot-docker\.venv\Scripts\python.exe' -m venv .venv
```

```powershell
$py = Join-Path $work '.venv\Scripts\python.exe'
```

```powershell
& $py -m pip install huggingface_hub
```

```powershell
$hf = Join-Path $work '.venv\Scripts\hf.exe'
```

## 모델 파일 받기

```powershell
& $hf download unsloth/gemma-4-12b-it-GGUF gemma-4-12b-it-Q4_K_M.gguf --local-dir .\models
```

```powershell
& $hf download google/embeddinggemma-2 --local-dir .\models\embeddinggemma-2
```

파일 접근 승인이 필요한 경우에는 모델 카드에서 사용 조건을 확인하고 Hugging Face CLI에서 해당 계정으로 로그인한 다음 다운로드 명령을 다시 실행합니다.

```powershell
& $hf auth login
```

```powershell
Get-Item -LiteralPath '.\models\gemma-4-12b-it-Q4_K_M.gguf','.\models\embeddinggemma-2\model.safetensors'
```

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath '.\models\gemma-4-12b-it-Q4_K_M.gguf'
```

두 파일이 있고 GGUF 체크섬을 확인했으면 [Step 03](Change_model03.md)으로 진행합니다.
