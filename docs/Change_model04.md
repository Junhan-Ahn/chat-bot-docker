# 모델 교체 Step 04 — CPU에서 검색 인덱스 생성

[Step 03](Change_model03.md)의 작업 복사본에서 진행합니다. 기존 FAISS 인덱스는 보관하고 새 문서 벡터를 `data/index/embeddinggemma-2`에 저장합니다. 문서와 검색 질문은 각각 EmbeddingGemma 2의 `Document`, `SearchQuery` 프롬프트를 사용합니다.

## CPU 패키지 설치 및 확인

```powershell
Set-Location $work
```

```powershell
& $py -m pip install --use-feature=truststore --index-url https://download.pytorch.org/whl/cpu 'torch==2.15.0+cpu'
```

```powershell
& $py -m pip install --use-feature=truststore 'sentence-transformers==6.1.0' 'faiss-cpu==1.16.1' 'numpy==2.4.6' 'Pillow==13.0.0'
```

```powershell
& $py -m pip install --use-feature=truststore --index-url https://download.pytorch.org/whl/cpu 'torch==2.15.0+cpu' 'torchvision==0.29.2+cpu'
```

Windows의 pip 24.0에서 사내 인증서 체인 검증 오류가 발생해 `--use-feature=truststore`로 Windows 신뢰 저장소를 사용했습니다. 텍스트 모드에서도 EmbeddingGemma 2의 공용 전처리기가 Pillow와 CPU용 TorchVision을 필요로 합니다. [인증서 설정](https://pip.pypa.io/en/stable/topics/https-certificates/#using-system-certificate-stores) · [모델 전처리기 의존성](https://huggingface.co/google/embeddinggemma-2/discussions/13)

```powershell
& $py -m pip check
```

```powershell
& $py -c "import torch; print(torch.__version__, torch.version.cuda); assert torch.version.cuda is None"
```

## 긴 문서의 CPU 처리 패치

기존 첫 배치에는 최대 14,564토큰짜리 조항이 포함됐고 15분 48초 후 첫 배치를 중단했습니다. 패치는 원본 조항을 최대 448토큰의 구간으로 나누고 32토큰을 겹쳐 처리합니다. 정규화한 구간 벡터를 합친 뒤 다시 정규화해 조항당 벡터 하나를 저장합니다. 원문·조항·파일명은 그대로 유지합니다. 인덱스와 질의 임베딩 모두 CPU FP32를 사용하고, 인덱스 생성의 PyTorch 스레드는 최대 4개로 제한합니다. 서로 다른 구간의 특징이 한 벡터에 합쳐지므로 긴 조항의 세부 내용은 검색 순위가 달라질 수 있습니다.

```powershell
$cpuPatch = Join-Path $deploy 'embeddinggemma-cpu.patch'
$patch = @'
--- a/app/build_embeddings.py
+++ b/app/build_embeddings.py
@@ -2,12 +2,52 @@
 import json
 import numpy as np
 import faiss
+import torch
 from sentence_transformers import SentenceTransformer
 
 ROOT = Path(__file__).resolve().parent.parent
 DATA_DIR = ROOT / "data" / "processed"
 INDEX_DIR = ROOT / "data" / "index" / "embeddinggemma-2"
 MODEL_DIR = ROOT / "models" / "embeddinggemma-2"
+WINDOW_TOKENS = 448
+WINDOW_OVERLAP = 32
+
+
+def text_windows(text, tokenizer):
+    offsets = tokenizer(
+        text, add_special_tokens=False, return_offsets_mapping=True, verbose=False
+    )["offset_mapping"]
+    if len(offsets) <= WINDOW_TOKENS:
+        yield text
+        return
+
+    for start in range(0, len(offsets) - WINDOW_OVERLAP, WINDOW_TOKENS - WINDOW_OVERLAP):
+        end = min(start + WINDOW_TOKENS, len(offsets))
+        yield text[offsets[start][0]:offsets[end - 1][1]]
+
+
+def embed_chunks(model, chunks):
+    texts, owners = [], []
+    for index, chunk in enumerate(chunks):
+        article = chunk.get("article") or ""
+        for window in text_windows(chunk["text"], model.tokenizer):
+            texts.append(f"{article}\n{window}")
+            owners.append(index)
+
+    print(f"Embedding windows: {len(texts)}", flush=True)
+    windows = model.encode(
+        texts,
+        prompt_name="Document",
+        batch_size=8,
+        show_progress_bar=True,
+        convert_to_numpy=True,
+        normalize_embeddings=True,
+    )
+    embeddings = np.zeros((len(chunks), windows.shape[1]), dtype=np.float32)
+    np.add.at(embeddings, owners, windows)
+    faiss.normalize_L2(embeddings)
+    return embeddings
+
 
 def main():
     INDEX_DIR.mkdir(parents=True, exist_ok=True)
@@ -16,22 +56,16 @@
     if not chunks:
         raise RuntimeError("검색할 문서 조항이 없습니다.")
     print(f"문서 조항 수: {len(chunks)}")
+    torch.set_num_threads(min(4, torch.get_num_threads()))
     model = SentenceTransformer(
         str(MODEL_DIR),
         device="cpu",
         local_files_only=True,
+        model_kwargs={"dtype": "float32"},
         config_kwargs={"vision_config": None, "audio_config": None},
     )
-    texts = [f"{c.get('article') or ''}\n{c['text']}" for c in chunks]
-    embeddings = model.encode(
-        texts,
-        prompt_name="Document",
-        batch_size=8,
-        show_progress_bar=True,
-        convert_to_numpy=True,
-        normalize_embeddings=True,
-    )
-    embeddings = np.asarray(embeddings, dtype=np.float32)
+    model.max_seq_length = 512
+    embeddings = embed_chunks(model, chunks)
     index = faiss.IndexFlatIP(embeddings.shape[1])
     index.add(embeddings)
     faiss.write_index(index, str(INDEX_DIR / "documents.faiss"))
--- a/app/semantic_search.py
+++ b/app/semantic_search.py
@@ -18,6 +18,7 @@
             str(MODEL_DIR),
             device="cpu",
             local_files_only=True,
+            model_kwargs={"dtype": "float32"},
             config_kwargs={"vision_config": None, "audio_config": None},
         )
         _index = faiss.read_index(str(INDEX_DIR / "documents.faiss"))
'@
[IO.File]::WriteAllText($cpuPatch, ($patch -replace '\r\n', [string][char]10) + [char]10, [Text.UTF8Encoding]::new($false))
```

```powershell
git apply --check $cpuPatch
```

```powershell
git apply $cpuPatch
```

## 인덱스 생성 및 파일 확인

```powershell
$env:HF_HUB_OFFLINE = '1'
```

```powershell
& $py -u -X utf8 -m app.build_embeddings
```

```powershell
Get-Item '.\data\index\embeddinggemma-2\documents.faiss','.\data\index\embeddinggemma-2\metadata.json' | Select-Object Name,Length
```

```powershell
& $py -c "import json, faiss; from pathlib import Path; p=Path('data/index/embeddinggemma-2'); i=faiss.read_index(str(p/'documents.faiss')); m=json.loads((p/'metadata.json').read_text(encoding='utf-8')); print('count:', i.ntotal, 'dimensions:', i.d); assert i.ntotal == len(m) > 0"
```

## 질문별 검색 결과 확인

초기 유사도 기준은 기존 값인 `0.45`를 사용합니다. 검색 결과에 문서명과 조항이 출력됩니다. 긍정 예시에는 관련 문서가 포함되는지, 부정 예시에는 관련 없는 문서가 반환되는지 확인합니다.

```powershell
$similarity = '0.45'
$env:CHATBOT_SEMANTIC_MIN_SIMILARITY = $similarity
```

```powershell
& $py -X utf8 -m app.hybrid_search '인턴'
```

```powershell
& $py -X utf8 -m app.hybrid_search '인턴제도'
```

```powershell
& $py -X utf8 -m app.hybrid_search '질병으로 장기간 출근할 수 없을 때'
```

```powershell
& $py -X utf8 -m app.hybrid_search '화성 우주선 주차 규정'
```

이전 모델의 기록에서 `인턴`의 검색 최고 유사도는 `0.2738`이고 `인턴제도`에는 `0.5391`이었습니다. 모델마다 점수 분포가 다르므로 새 모델은 문서의 실제 관련성과 최종 검색 결과로 평가합니다. 유사도 기준을 조정했다면 `$similarity`에 검증한 값을 저장하고 네 질문을 다시 실행합니다. 

## 실행 결과

| 항목 | 확인한 값 |
| --- | ---: |
| 입력 조항 | 3,655개 |
| 임베딩 구간 | 4,528개 |
| 배치 | 566개 |
| 배치 처리 시간 | 23분 7초 |
| FAISS 등록 벡터 | 3,655개 |
| 벡터 차원 | 768 |

기준 `0.45`에서 `인턴`과 `인턴제도` 모두 관련 인사규정 제10조가 1위였고, `화성 우주선 주차 규정`에도 무관한 문서가 반환됐습니다. 두 인턴 질문의 최고 유사도는 각각 0.7265, 0.7416이고 우주선 질문은 0.7006이었습니다. `0.72` 재시험에서는 `인턴`의 1위를 유지하고 우주선 질문에는 검색 결과가 없었습니다. 다른 부정 예시 `코끼리 사육 수당 지급 기준`은 0.7361이므로 `0.72`에서도 통과할 수 있습니다. `0.72`는 다음 테스트 배포의 시작값으로 사용합니다.

```powershell
$similarity = '0.72'
$env:CHATBOT_SEMANTIC_MIN_SIMILARITY = $similarity
```

[Step 05](Change_model05.md)에서 백엔드 이미지를 빌드합니다.
