# 모델 교체 Step 03 — 작업 복사본에 백엔드 변경 적용

다음 변경은 [Step 01](Change_model01.md)에서 만든 `D:\chat-bot-docker-change-model`에 적용합니다.

| 파일 | 바꾸는 부분 |
| --- | --- |
| `app/main.py` | Gemma 4 GGUF를 기본으로 사용하고 `CHATBOT_MODEL_PATH`로 모델 경로를 지정할 수 있게 함 |
| `app/build_embeddings.py` | EmbeddingGemma 2를 CPU 텍스트 전용으로 로드하고 `Document` 프롬프트로 새 인덱스 생성 |
| `app/semantic_search.py` | 같은 모델을 CPU로 로드하고 `SearchQuery` 프롬프트와 별도 인덱스로 질문 검색 |
| `app/hybrid_search.py` | `CHATBOT_SEMANTIC_MIN_SIMILARITY`로 검색 기준값을 시험할 수 있게 함 |
| `requirements-docker.txt`, `Dockerfile` | `sentence-transformers 6.1.0`과 `llama-cpp-python 0.3.29` CUDA wheel을 사용 |

임베딩 처리에는 CPU용 PyTorch를 사용합니다. Llama 런타임은 Gemma 4 아키텍처를 지원하는 배포판으로 교체하며, 실제 L4 로딩은 [Step 07](Change_model07.md)에서 확인합니다. [EmbeddingGemma 2 개발자 가이드](https://developers.googleblog.com/embeddinggemma-2-the-developer-guide/) · [llama-cpp-python 변경 기록](https://github.com/abetlen/llama-cpp-python/blob/main/CHANGELOG.md) · [CUDA 12.4 배포 파일](https://abetlen.github.io/llama-cpp-python/whl/cu124/llama-cpp-python/)

## 패치 준비 및 확인

```powershell
Set-Location $work
```

아래 블록 전체를 한 번에 입력해 패치 파일을 저장합니다.

```powershell
$patchPath = Join-Path $deploy 'change-model.patch'
$patch = @'
diff --git a/Dockerfile b/Dockerfile
--- a/Dockerfile
+++ b/Dockerfile
@@ -51,7 +51,7 @@
     fi \
     && python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu 'torch==2.15.0+cpu' \
     && python -m pip install --no-cache-dir -r /tmp/requirements-docker.txt \
-       'llama-cpp-python @ https://github.com/abetlen/llama-cpp-python/releases/download/v0.3.16-cu124/llama_cpp_python-0.3.16-cp312-cp312-linux_x86_64.whl' \
+       'llama-cpp-python @ https://github.com/abetlen/llama-cpp-python/releases/download/v0.3.29-cu124/llama_cpp_python-0.3.29-py3-none-manylinux_2_35_x86_64.whl' \
     && python -m pip check \
     && rm -f /tmp/pip-ca-bundle.pem
 
diff --git a/requirements-docker.txt b/requirements-docker.txt
--- a/requirements-docker.txt
+++ b/requirements-docker.txt
@@ -1,8 +1,8 @@
 fastapi==0.163.1
 pydantic==2.14.3
 uvicorn==0.54.0
-llama-cpp-python==0.3.16
+llama-cpp-python==0.3.29
 numpy==2.4.6
 faiss-cpu==1.16.1
-sentence-transformers==5.7.0
+sentence-transformers==6.1.0
 torch==2.15.0
diff --git a/app/main.py b/app/main.py
--- a/app/main.py
+++ b/app/main.py
@@ -17,11 +17,10 @@
 from app.topic_search import TOPIC_RULES, article_title, leave_types, topic_name, topic_search
 from search_documents import CHUNKS_FILE
 
-MODEL_PATH = (
-    PROJECT_DIR
-    / "models"
-    / "Llama-3.2-3B-Instruct-Q4_K_M.gguf"
-)
+MODEL_PATH = Path(os.environ.get(
+    "CHATBOT_MODEL_PATH",
+    str(PROJECT_DIR / "models" / "gemma-4-12b-it-Q4_K_M.gguf"),
+))
 
 llm = None
 llm_lock = Lock()
diff --git a/app/build_embeddings.py b/app/build_embeddings.py
--- a/app/build_embeddings.py
+++ b/app/build_embeddings.py
@@ -6,9 +6,8 @@
 
 ROOT = Path(__file__).resolve().parent.parent
 DATA_DIR = ROOT / "data" / "processed"
-INDEX_DIR = ROOT / "data" / "index"
-MODEL_DIR = ROOT / "models" / "ko-sroberta-multitask"
-MODEL_NAME = "jhgan/ko-sroberta-multitask"
+INDEX_DIR = ROOT / "data" / "index" / "embeddinggemma-2"
+MODEL_DIR = ROOT / "models" / "embeddinggemma-2"
 
 def main():
     INDEX_DIR.mkdir(parents=True, exist_ok=True)
@@ -17,14 +16,21 @@
     if not chunks:
         raise RuntimeError("검색할 문서 조항이 없습니다.")
     print(f"문서 조항 수: {len(chunks)}")
-    if MODEL_DIR.exists():
-        model = SentenceTransformer(str(MODEL_DIR), device="cpu")
-    else:
-        model = SentenceTransformer(MODEL_NAME, device="cpu")
-        model.save(str(MODEL_DIR))
+    model = SentenceTransformer(
+        str(MODEL_DIR),
+        device="cpu",
+        local_files_only=True,
+        config_kwargs={"vision_config": None, "audio_config": None},
+    )
     texts = [f"{c.get('article') or ''}\n{c['text']}" for c in chunks]
-    embeddings = model.encode(texts, batch_size=8, show_progress_bar=True,
-                              convert_to_numpy=True, normalize_embeddings=True)
+    embeddings = model.encode(
+        texts,
+        prompt_name="Document",
+        batch_size=8,
+        show_progress_bar=True,
+        convert_to_numpy=True,
+        normalize_embeddings=True,
+    )
     embeddings = np.asarray(embeddings, dtype=np.float32)
     index = faiss.IndexFlatIP(embeddings.shape[1])
     index.add(embeddings)
diff --git a/app/semantic_search.py b/app/semantic_search.py
--- a/app/semantic_search.py
+++ b/app/semantic_search.py
@@ -5,8 +5,8 @@
 from sentence_transformers import SentenceTransformer
 
 ROOT = Path(__file__).resolve().parent.parent
-INDEX_DIR = ROOT / "data" / "index"
-MODEL_DIR = ROOT / "models" / "ko-sroberta-multitask"
+INDEX_DIR = ROOT / "data" / "index" / "embeddinggemma-2"
+MODEL_DIR = ROOT / "models" / "embeddinggemma-2"
 _model = None
 _index = None
 _metadata = None
@@ -14,7 +14,12 @@
 def load_search_engine():
     global _model, _index, _metadata
     if _model is None:
-        _model = SentenceTransformer(str(MODEL_DIR), device="cpu")
+        _model = SentenceTransformer(
+            str(MODEL_DIR),
+            device="cpu",
+            local_files_only=True,
+            config_kwargs={"vision_config": None, "audio_config": None},
+        )
         _index = faiss.read_index(str(INDEX_DIR / "documents.faiss"))
         _metadata = json.loads((INDEX_DIR / "metadata.json").read_text(encoding="utf-8"))
         if _index.ntotal != len(_metadata):
@@ -24,8 +29,15 @@
     load_search_engine()
     if not query.strip() or top_k < 1:
         return []
-    query_vector = np.asarray(_model.encode([query], convert_to_numpy=True,
-                                            normalize_embeddings=True), dtype=np.float32)
+    query_vector = np.asarray(
+        _model.encode(
+            [query],
+            prompt_name="SearchQuery",
+            convert_to_numpy=True,
+            normalize_embeddings=True,
+        ),
+        dtype=np.float32,
+    )
     scores, indices = _index.search(query_vector, min(top_k, _index.ntotal))
     return [(float(score), _metadata[int(idx)]) for score, idx in
             zip(scores[0], indices[0]) if idx >= 0]
diff --git a/app/hybrid_search.py b/app/hybrid_search.py
--- a/app/hybrid_search.py
+++ b/app/hybrid_search.py
@@ -1,3 +1,4 @@
+import os
 import re
 import sys
 
@@ -8,7 +9,7 @@
 KEYWORD_WEIGHT = 1
 SEMANTIC_WEIGHT = 2
 SEMANTIC_BOOST_LIMIT = 3
-MIN_SEMANTIC_SIMILARITY = 0.45
+MIN_SEMANTIC_SIMILARITY = float(os.environ.get("CHATBOT_SEMANTIC_MIN_SIMILARITY", "0.45"))
 
 SHORT_QUERIES = {
     "휴가": "휴가제도",
'@
[IO.File]::WriteAllText($patchPath, ($patch -replace '\r\n', [string][char]10) + [char]10)
```

```powershell
git apply --check $patchPath
```

검사가 성공하면 적용합니다.

```powershell
git apply $patchPath
```

```powershell
git diff --check -- Dockerfile requirements-docker.txt app
```

```powershell
git diff --stat -- Dockerfile requirements-docker.txt app
```

위 표의 소스·빌드 파일 여섯 개가 바뀐 것을 확인한 뒤, [Step 04](Change_model04.md)에서 인덱스를 만듭니다.

## 적용 결과

`D:\chat-bot-docker-change-model`에서 초기 패치 적용을 확인했습니다. 대상 소스·빌드 파일 6개에 42줄 추가와 24줄 삭제가 있었고, 지정한 파일의 `git diff --check`를 통과했습니다. 긴 문서의 CPU 처리 변경은 [Step 04](Change_model04.md), Docker 이미지 의존성 변경은 [Step 05](Change_model05.md)에 이어서 기록했습니다.
