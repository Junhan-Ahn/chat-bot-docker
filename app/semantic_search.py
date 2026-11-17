from pathlib import Path
import json
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parent.parent
INDEX_DIR = ROOT / "data" / "index"
MODEL_DIR = ROOT / "models" / "ko-sroberta-multitask"
_model = None
_index = None
_metadata = None

def load_search_engine():
    global _model, _index, _metadata
    if _model is None:
        _model = SentenceTransformer(str(MODEL_DIR), device="cpu")
        _index = faiss.read_index(str(INDEX_DIR / "documents.faiss"))
        _metadata = json.loads((INDEX_DIR / "metadata.json").read_text(encoding="utf-8"))
        if _index.ntotal != len(_metadata):
            raise RuntimeError("FAISS 인덱스와 메타데이터 개수가 일치하지 않습니다.")

def semantic_search(query, top_k=5):
    load_search_engine()
    if not query.strip() or top_k < 1:
        return []
    query_vector = np.asarray(_model.encode([query], convert_to_numpy=True,
                                            normalize_embeddings=True), dtype=np.float32)
    scores, indices = _index.search(query_vector, min(top_k, _index.ntotal))
    return [(float(score), _metadata[int(idx)]) for score, idx in
            zip(scores[0], indices[0]) if idx >= 0]

if __name__ == "__main__":
    import sys
    query = " ".join(sys.argv[1:]) or "질병으로 장기간 출근할 수 없을 때"
    print("질문:", query)
    for rank, (score, item) in enumerate(semantic_search(query), 1):
        print("-" * 50)
        print("순위:", rank, "문서:", item["source"], "조항:", item["article"])
        print("유사도:", round(score, 4))
        print("본문:", item["text"][:200])
