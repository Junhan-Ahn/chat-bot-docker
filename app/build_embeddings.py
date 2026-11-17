from pathlib import Path
import json
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "processed"
INDEX_DIR = ROOT / "data" / "index"
MODEL_DIR = ROOT / "models" / "ko-sroberta-multitask"
MODEL_NAME = "jhgan/ko-sroberta-multitask"

def main():
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    chunks = json.loads((DATA_DIR / "chunks.json").read_text(encoding="utf-8"))
    chunks = [c for c in chunks if c.get("text", "").strip()]
    if not chunks:
        raise RuntimeError("검색할 문서 조항이 없습니다.")
    print(f"문서 조항 수: {len(chunks)}")
    if MODEL_DIR.exists():
        model = SentenceTransformer(str(MODEL_DIR), device="cpu")
    else:
        model = SentenceTransformer(MODEL_NAME, device="cpu")
        model.save(str(MODEL_DIR))
    texts = [f"{c.get('article') or ''}\n{c['text']}" for c in chunks]
    embeddings = model.encode(texts, batch_size=8, show_progress_bar=True,
                              convert_to_numpy=True, normalize_embeddings=True)
    embeddings = np.asarray(embeddings, dtype=np.float32)
    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(embeddings)
    faiss.write_index(index, str(INDEX_DIR / "documents.faiss"))
    (INDEX_DIR / "metadata.json").write_text(
        json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")
    print("FAISS 인덱스 생성 완료 / 벡터 차원:", embeddings.shape[1],
          "/ 등록 조항:", index.ntotal)

if __name__ == "__main__":
    main()
