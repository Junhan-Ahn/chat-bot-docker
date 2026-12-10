# 모델 교체 Step 04 — CPU에서 검색 인덱스 생성

[Step 03](Change_model03.md)의 작업 복사본에서 진행합니다. 기존 FAISS 인덱스는 보관하고 새 문서 벡터를 `data/index/embeddinggemma-2`에 저장합니다. 문서와 검색 질문은 각각 EmbeddingGemma 2의 `Document`, `SearchQuery` 프롬프트를 사용합니다.

## CPU 패키지 설치 및 확인

```powershell
Set-Location $work
```

```powershell
& $py -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch==2.15.0+cpu'
```

```powershell
& $py -m pip install 'sentence-transformers==6.1.0' 'faiss-cpu==1.16.1' 'numpy==2.4.6'
```

```powershell
& $py -m pip check
```

```powershell
& $py -c "import torch; print(torch.__version__, torch.version.cuda); assert torch.version.cuda is None"
```

## 인덱스 생성 및 파일 확인

```powershell
$env:HF_HUB_OFFLINE = '1'
```

```powershell
& $py -X utf8 -m app.build_embeddings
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

이전 모델의 기록에서 `인턴`의 검색 최고 유사도는 `0.2738`이고 `인턴제도`에는 `0.5391`이었습니다. 모델마다 점수 분포가 다르므로 새 모델은 문서의 실제 관련성과 최종 검색 결과로 평가합니다. 유사도 기준을 조정했다면 `$similarity`에 검증한 값을 저장하고 네 질문을 다시 실행합니다. 모델·인덱스와 검색 결과를 확인했으면 [Step 05](Change_model05.md)로 이동합니다.
