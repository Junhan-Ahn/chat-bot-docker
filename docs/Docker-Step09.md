# Docker Step 09 — 사내 문서 갱신과 검색 인덱스 복구

2026년 12월 11일, Ubuntu 서버의 `~/chat-bot-gemma-docker`에서 문서를 갱신하고 EmbeddingGemma 2 인덱스를 다시 생성했습니다. Windows에서 파일을 준비하고 PowerShell로 전송했습니다. 서버 명령은 SSH로 접속한 뒤 Bash에서 실행했습니다. [Docker Step 08](Docker-Step08.md)에서 정리한 컨테이너 시작·중지 방식에 이어지는 작업입니다.

## 작업 결과

| 항목 | 결과 |
| --- | --- |
| HWP → HWPX 변환 | 104개 중 검증 통과 100개, 원본 대조 대상 4개 |
| 전송 | 준비 폴더의 HWPX 101개와 PDF 25개 전송 후, 별도 폴더의 원본 HWPX 8개 추가 전송 |
| PDF 점검 | 17개 본문 추출, 7개는 본문 0자, 1개는 UTF-8 오류 |
| OCR 시험 | PDF 7개에서 16쪽 텍스트 생성. 원본 대조가 필요한 결과는 인덱스에서 제외 |
| 새 조항 데이터 | HWPX 107개, PDF 17개, 검색 단위 5,812개, 제외 10개 |
| CPU 임베딩 | 긴 조항 14개만 분할, 입력 5,845개, 배치 처리 9분 36초, 768차원 벡터 5,812개 |
| 검색 수정안 | 같은 PDF의 중복 86개 정리, 본문이 일치한 인턴 조항 벡터 4개 재사용, 결과 벡터 5,726개 |

## 1. Windows에서 HWPX 준비 및 서버 전송

같은 제목에서 개정일만 다른 파일은 최신본을 선택했습니다. 기존에 배포한 문서와 충돌하거나 변환 결과의 본문이 달라진 파일은 제외할 파일명으로 따로 기록합니다.

PowerShell에서 `rhwp` v0.9.2의 로컬 실행 파일을 지정합니다. `--verify`는 HWPX 재파싱 결과, `--verify-pages`는 렌더 페이지 수를 검사합니다. 종료 코드가 0이어도 본문에 차이가 있는 파일은 따로 확인합니다. 이때 생성한 변환 검토 CSV에는 원본·변환본의 글자 수, 페이지 수, 본문 일치 여부를 기록했습니다.

```powershell
$project = 'D:\chat-bot-docker-change-model'
$rhwp = 'D:\chat-bot-model-deploy\tools\rhwp\v0.9.2\rhwp\rhwp.exe'
Get-FileHash -Algorithm SHA256 -LiteralPath $rhwp
& $rhwp export-hwpx --help

$converted = Join-Path $project ('data\documents-hwpx-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $converted | Out-Null
Get-ChildItem -LiteralPath (Join-Path $project 'data\documents') -Filter '*.hwp' -File |
  ForEach-Object {
    $target = Join-Path $converted ($_.BaseName + '.hwpx')
    & $rhwp export-hwpx $_.FullName $target --verify --verify-pages
    if ($LASTEXITCODE -ne 0) {
      Write-Warning "$($_.Name) 변환 확인 필요 (종료 코드 $LASTEXITCODE)"
    }
  }
```

검토한 HWPX와 PDF를 `data\documents_hwpx`에 모읍니다. `data\documents`에 따로 남아 있는 원본 HWPX도 선택합니다. 준비 폴더와 원본 폴더의 파일명과 SHA256을 비교한 뒤, 전송할 파일만 지정합니다.

```powershell
$linuxServer = Read-Host 'SSH 계정@서버'
$sshPort = 22
ssh -p $sshPort $linuxServer 'mkdir -p ~/chat-bot-gemma-docker/data/documents'

$prepared = @(Get-ChildItem -LiteralPath (Join-Path $project 'data\documents_hwpx') -File |
  Where-Object Extension -In '.hwpx', '.pdf' | Select-Object -ExpandProperty FullName)
scp -P $sshPort @prepared "${linuxServer}:chat-bot-gemma-docker/data/documents/"
if ($LASTEXITCODE -ne 0) { throw '준비 문서 전송 실패' }

$native = @(Get-ChildItem -LiteralPath (Join-Path $project 'data\documents') -Filter '*.hwpx' -File |
  Select-Object -ExpandProperty FullName)
scp -P $sshPort @native "${linuxServer}:chat-bot-gemma-docker/data/documents/"
if ($LASTEXITCODE -ne 0) { throw '원본 HWPX 전송 실패' }

$hashes = ssh -p $sshPort $linuxServer "set -o pipefail; cd ~/chat-bot-gemma-docker && find data/documents -type f -exec sha256sum {} + | cut -c1-64"
if ($LASTEXITCODE -ne 0) { throw '서버 SHA256 확인 실패' }
$missing = @(@($prepared + $native) | Where-Object {
  (Get-FileHash -LiteralPath $_ -Algorithm SHA256).Hash -notin $hashes
})
if ($missing.Count) { $missing; throw '서버에서 SHA256 일치 파일을 찾지 못했습니다.' }
'서버 전송 파일 SHA256 확인 완료'
```

## 2. Linux에서 본문 추출 가능 여부 확인

SSH로 Linux에 접속한 뒤 실행합니다.

```bash
cd "$HOME/chat-bot-gemma-docker"
sudo apt update
sudo apt install poppler-utils
command -v pdftotext
find data/documents -type f \( -iname '*.hwpx' -o -iname '*.pdf' \) -printf '%f\n'
```

HWPX는 ZIP 내부의 `Contents/content.hpf`와 `section*.xml`을 읽습니다. PDF는 `pdftotext -layout -enc UTF-8` 출력을 검사합니다.

```bash
find data/documents -type f -iname '*.pdf' -print0 |
while IFS= read -r -d '' file; do
  if chars=$(set -o pipefail
    pdftotext -layout -enc UTF-8 "$file" - |
      python3 -c 'import sys; print(len(sys.stdin.buffer.read().decode("utf-8").strip()))'
  ); then
    printf '%s\t%s\n' "$chars" "$file"
  else
    printf '추출 오류\t%s\n' "$file"
  fi
done
```

본문이 0자인 PDF는 `pdfimages`로 페이지가 이미지인지 확인했습니다. Ubuntu 호스트에 OCR 엔진과 언어팩을 설치해 표본을 검사했습니다. `pdfinfo`의 메타데이터 때문에 `grep`이 바이너리로 판단할 수 있어 `-a`를 사용합니다. `pdf_sample`에는 점검할 PDF 경로를 넣습니다.

```bash
read -r -p '스캔 PDF 경로: ' pdf_sample
pdfinfo "$pdf_sample" | grep -aE '^(Pages|Encrypted|Page size):'
pdfimages -list "$pdf_sample" | head -n 15

sudo apt install tesseract-ocr tesseract-ocr-kor tesseract-ocr-eng
tesseract --list-langs
(
  set -o pipefail
  pdftoppm -f 2 -l 2 -r 300 -png -singlefile "$pdf_sample" |
    tesseract stdin stdout -l kor+eng --dpi 300 --psm 4
)
```

OCR 표본에서 연령 숫자가 잘못 인식됐습니다. 별도로 시험한 일괄 OCR은 16쪽을 읽었고, 운영 인덱스에서는 본문 0자인 스캔 PDF 7개를 제외했습니다. UTF-8 오류가 난 PDF는 245쪽 중 217쪽에서 오류가 보고됐습니다. `python3-pypdf`로 교차 확인했을 때도 UTF-8로 저장할 수 없는 코드 포인트가 나와 해당 파일을 제외했습니다.

```bash
sudo apt install python3-pypdf
read -r -p 'UTF-8 오류 PDF 경로: ' pdf_error
python3 - "$pdf_error" <<'PY'
import re
import sys
from pypdf import PdfReader

reader = PdfReader(sys.argv[1])
affected = [
    number for number, page in enumerate(reader.pages, 1)
    if re.search(r"[\ud800-\udfff\ufffd]", page.extract_text(extraction_mode="layout"))
]
print(f"전체 {len(reader.pages)}쪽 / 오류 {len(affected)}쪽")
PY
```

## 3. 조항 데이터 생성

운영 경로는 `data/processed/chunks.json`과 `data/index/embeddinggemma-2/`입니다. 정지 전에 아래 명령으로 마운트 경로를 확인하고 현재 세 파일을 보관합니다. 초기 작업에서는 `processed_org`와 `index_org`에 3,655개 조항 버전을 백업했습니다.

```bash
cd "$HOME/chat-bot-gemma-docker"
backend=chat-bot-gemma-docker-backend-1
docker inspect --format '{{range .Mounts}}{{println .Source "->" .Destination}}{{end}}' "$backend"
mkdir -p data/processed data/index
snapshot="$(mktemp -d "$PWD/data/before-reindex.XXXXXX")"
cp -a -- data/processed data/index "$snapshot/"
printf '현재 운영 파일 백업: %s\n' "$snapshot"
rag_tools="$(mktemp -d)"
docker cp "$backend:/app/app/chunk_documents.py" "$rag_tools/"
docker stop "$backend"
```

아래 예시는 `$rag_tools/exclude.txt`가 있으면 한 줄에 파일명 하나씩 읽습니다. 이번 작업에서 여기에 본문이 달라진 HWPX 1개와 최신 개정본이 있는 HWPX 1개를 지정했습니다. PDF 본문이 비었거나 UTF-8 디코딩에 실패한 경우는 자동으로 제외합니다. 제외 목록이 필요하면 `nano "$rag_tools/exclude.txt"`로 작성합니다.

```bash
python3 -B - "$rag_tools" <<'PY'
import json
import posixpath
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

tools_dir = Path(sys.argv[1])
sys.path.insert(0, str(tools_dir))
from chunk_documents import split_articles

def read_hwpx(path):
    lines = []
    with ZipFile(path) as package:
        manifest = ET.fromstring(package.read("Contents/content.hpf"))
        items = {
            item.attrib["id"]: item.attrib["href"]
            for item in manifest.findall(".//{*}manifest/{*}item")
        }
        members = set(package.namelist())
        for ref in manifest.findall(".//{*}spine/{*}itemref"):
            href = posixpath.normpath(items[ref.attrib["idref"]])
            if not re.fullmatch(r"section\d+\.xml", posixpath.basename(href)):
                continue
            member = href if href in members else posixpath.join("Contents", href)
            section = ET.fromstring(package.read(member))
            for paragraph in section.iterfind(".//{*}p"):
                line = "".join(
                    "".join(node.itertext())
                    for node in paragraph.findall("./{*}run/{*}t")
                ).strip()
                if line:
                    lines.append(line)
    return [(None, "\n".join(lines))]

def read_pdf(path):
    result = subprocess.run(
        ["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"],
        capture_output=True,
        check=True,
    )
    return list(enumerate(result.stdout.decode("utf-8").split("\f"), 1))

excluded_file = tools_dir / "exclude.txt"
excluded = set(excluded_file.read_text(encoding="utf-8").splitlines()) if excluded_file.is_file() else set()
readers = {".hwpx": read_hwpx, ".pdf": read_pdf}
root = Path("data/documents")
rows = []
counts = Counter()

for path in sorted(root.rglob("*")):
    kind = path.suffix.lower()
    if not path.is_file() or kind not in readers:
        continue
    source = path.relative_to(root).as_posix()
    try:
        if path.name in excluded:
            raise ValueError("검토에서 제외")
        pages = readers[kind](path)
        if not any(text.strip() for _, text in pages):
            raise ValueError("본문 0자")
        if any("\ufffd" in text for _, text in pages):
            raise ValueError("본문에 대체 문자 발견")
    except (OSError, ValueError, KeyError, BadZipFile, ET.ParseError,
            subprocess.CalledProcessError) as error:
        counts["excluded"] += 1
        print(f"제외: {source} / {error}")
        continue

    counts[kind] += 1
    for page, text in pages:
        for item in split_articles(text):
            rows.append({"id": len(rows) + 1, "source": source, "page": page, **item})

if not rows:
    raise SystemExit("조항이 추출되지 않았습니다.")

output = Path("data/processed/chunks.json")
temporary = output.with_suffix(".json.new")
temporary.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
temporary.replace(output)
print(f"HWPX {counts['.hwpx']}개 / PDF {counts['.pdf']}개 / 제외 {counts['excluded']}개")
print(f"검색 단위 {len(rows)}개 / {output}")
PY
```

## 4. CPU에서 EmbeddingGemma 2 인덱스 생성

이미지에 포함된 빠른 빌더는 448토큰과 32토큰 겹침, 배치 8을 사용합니다. 처음 시도한 조항 전체 입력 방식은 모델 기본 길이가 `int(1e30)`으로 표시된 상태에서 첫 배치에 종료됐습니다. 이 값은 토크나이저의 기본 표시값입니다. [모델 카드의 입력 한도](https://huggingface.co/google/embeddinggemma-2/blob/main/README.md#context-limits) · [토크나이저 설정](https://huggingface.co/docs/transformers/main_classes/tokenizer)

완료한 방식은 모델 입력 한도를 8,192토큰으로 지정하고 본문이 8,000토큰보다 긴 조항만 128토큰을 겹쳐 나눕니다. CPU에서 배치 1로 실행하고, 구간별 벡터를 합쳐 조항당 768차원 벡터 하나를 만듭니다.

```bash
docker run -i --pull=never --network none \
  --name "chat-bot-gemma-index-long-$(date +%s)" \
  --user "$(id -u):$(id -g)" \
  --mount "type=bind,source=$PWD/models,target=/app/models,readonly" \
  --mount "type=bind,source=$PWD/data/processed,target=/app/data/processed,readonly" \
  --mount "type=bind,source=$PWD/data/index,target=/app/data/index" \
  --entrypoint python \
  chat-bot-backend:gemma4-12b-eg2-v1 -B -u - <<'PY'
import json
from pathlib import Path

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

root = Path("/app")
chunks = json.loads((root / "data/processed/chunks.json").read_text(encoding="utf-8"))
if not chunks or any(not row["text"].strip() for row in chunks):
    raise SystemExit("검색할 조항이 비어 있습니다.")

model = SentenceTransformer(
    str(root / "models/embeddinggemma-2"),
    device="cpu",
    local_files_only=True,
    model_kwargs={"dtype": "float32"},
    config_kwargs={"vision_config": None, "audio_config": None},
)
model.max_seq_length = 8192
window, overlap = 8000, 128
texts, owners = [], []
split_count = 0
for number, row in enumerate(chunks):
    text = f"{row.get('article') or ''}\n{row['text']}"
    offsets = model.tokenizer(
        text, add_special_tokens=False, return_offsets_mapping=True, verbose=False,
    )["offset_mapping"]
    if len(offsets) <= window:
        texts.append(text)
        owners.append(number)
        continue
    split_count += 1
    for start in range(0, len(offsets), window - overlap):
        end = min(start + window, len(offsets))
        texts.append(text[offsets[start][0]:offsets[end - 1][1]])
        owners.append(number)
        if end == len(offsets):
            break

print(f"조항 {len(chunks)}개 / 분할 {split_count}개 / 입력 {len(texts)}개")
encoded = model.encode(
    texts, prompt_name="Document", batch_size=1, show_progress_bar=True,
    convert_to_numpy=True, normalize_embeddings=True,
)
vectors = np.zeros((len(chunks), encoded.shape[1]), dtype=np.float32)
np.add.at(vectors, owners, encoded)
faiss.normalize_L2(vectors)
if vectors.shape[1] != 768:
    raise RuntimeError(f"예상과 다른 벡터 차원: {vectors.shape[1]}")

index = faiss.IndexFlatIP(vectors.shape[1])
index.add(vectors)
output = root / "data/index/embeddinggemma-2"
output.mkdir(parents=True, exist_ok=True)
faiss.write_index(index, str(output / "documents.faiss"))
(output / "metadata.json").write_text(
    json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(f"FAISS 인덱스 생성 완료 / 벡터 차원: {index.d} / 등록 조항: {index.ntotal}")
PY

test -s data/index/embeddinggemma-2/documents.faiss &&
  cmp data/processed/chunks.json data/index/embeddinggemma-2/metadata.json &&
  docker start chat-bot-gemma-docker-backend-1

curl -fsS --retry 15 --retry-delay 3 --retry-all-errors --max-time 5 \
  http://127.0.0.1:18001/health
```

갑자기 종료되면 `docker ps -a --filter name=chat-bot-gemma-index-long-`에서 컨테이너 이름을 확인하고 아래 두 명령으로 상태를 조회합니다.

```bash
read -r -p '임베딩 컨테이너 이름: ' index_job
docker inspect --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}' "$index_job"
docker events --since 30m --until "$(date --iso-8601=seconds)" \
  --filter "container=$index_job" --filter event=oom --filter event=die
```

## 5. 인턴 검색 회귀 수정

신규 인덱스는 `인턴`과 `인턴제도`의 의미 검색 상위 20개를 PDF 본문 두 종류의 중복 항목으로 채웠습니다. 최신 인사규정 제10조와 제14조는 변환 전후 본문이 동일했습니다. `인턴`의 인사규정 최고 점수는 0.714018, `인턴제도`의 인사규정 제14조는 0.732457로 23위였습니다. 운영 기준은 0.72입니다.

같은 PDF 안의 동일 검색 항목만 정리하고, 본문과 조항 번호가 일치하는 인턴 항목의 벡터를 이전 인덱스에서 재사용했습니다. 아래 명령은 `data/index_org/embeddinggemma-2` 백업을 사용하는 12월 11일 복구 절차입니다.

```bash
cd "$HOME/chat-bot-gemma-docker"
rag_fix="$(mktemp -d "$PWD/data/search-fix.XXXXXX")"
docker run --rm -i --pull=never --network none \
  --user "$(id -u):$(id -g)" \
  --mount "type=bind,source=$PWD/models,target=/app/models,readonly" \
  --mount "type=bind,source=$PWD/data,target=/app/data,readonly" \
  --mount "type=bind,source=$rag_fix,target=/out" \
  --env CHATBOT_SEMANTIC_MIN_SIMILARITY=0.72 \
  --entrypoint python \
  chat-bot-backend:gemma4-12b-eg2-v1 -B -u - <<'PY'
import json
from pathlib import Path

import faiss
import numpy as np

from app import semantic_search as semantic
from app.hybrid_search import duplicate_key, hybrid_search

def is_intern_article(row):
    return (
        "인사규정(" in row["source"].replace(" ", "")
        and row["article"] in {"제10조", "제14조"}
        and "인턴" in row["text"]
    )

semantic.load_search_engine()
current_index, current_rows = semantic._index, semantic._metadata
chunks = json.loads(Path("/app/data/processed/chunks.json").read_text(encoding="utf-8"))
if chunks != current_rows:
    raise SystemExit("현재 조항과 메타데이터가 다릅니다.")

backup = Path("/app/data/index_org/embeddinggemma-2")
old_index = faiss.read_index(str(backup / "documents.faiss"))
old_rows = json.loads((backup / "metadata.json").read_text(encoding="utf-8"))
if old_index.ntotal != len(old_rows) or current_index.d != old_index.d:
    raise SystemExit("백업 인덱스와 메타데이터를 확인해 주세요.")

old_vectors = {
    (row["article"], row["text"]): old_index.reconstruct(position)
    for position, row in enumerate(old_rows)
    if is_intern_article(row)
}
rows, vectors = [], []
seen_pdf = set()
removed = reused = 0
for position, row in enumerate(current_rows):
    if row["source"].lower().endswith(".pdf"):
        key = duplicate_key(row)
        if key in seen_pdf:
            removed += 1
            continue
        seen_pdf.add(key)

    previous = old_vectors.get((row["article"], row["text"])) if is_intern_article(row) else None
    vectors.append(current_index.reconstruct(position) if previous is None else previous)
    rows.append(row)
    reused += previous is not None

if (removed, reused, len(rows)) != (86, 4, 5726):
    raise SystemExit(f"기록과 다른 결과: 중복 {removed}, 재사용 {reused}, 조항 {len(rows)}")

index = faiss.IndexFlatIP(current_index.d)
index.add(np.asarray(vectors, dtype=np.float32))
semantic._index, semantic._metadata = index, rows
for question in ("인턴", "인턴제도"):
    hits = hybrid_search(question, top_k=3)
    if not any(is_intern_article(row) and "2026. 6. 9." in row["source"] for _, row in hits):
        raise SystemExit(f"최신 인사규정 검색 실패: {question}")
if hybrid_search("화성 우주선 주차 규정", top_k=3):
    raise SystemExit("무관한 질문에 검색 결과가 나왔습니다.")

output = Path("/out")
payload = json.dumps(rows, ensure_ascii=False, indent=2)
(output / "chunks.json").write_text(payload, encoding="utf-8")
(output / "metadata.json").write_text(payload, encoding="utf-8")
faiss.write_index(index, str(output / "documents.faiss"))
print(f"수정안 검증 통과 / 벡터 {index.ntotal}개 / 차원 {index.d}")
PY
```

시험에서 `인턴`은 최신 인사규정 제10조가 1위, `인턴제도`는 같은 조항이 2위였습니다. 무관한 질문에는 검색 결과가 없었습니다. 검증이 통과한 세 파일을 기존 경로에 반영합니다.

```bash
(
  set -eu
  fix="${rag_fix:?수정안 작업 폴더를 지정하세요}"
  processed=data/processed
  index=data/index/embeddinggemma-2
  backend=chat-bot-gemma-docker-backend-1

  test -s "$fix/documents.faiss"
  cmp "$fix/chunks.json" "$fix/metadata.json"
  backup="$(mktemp -d "$fix/before.XXXXXX")"
  cp -p -- "$processed/chunks.json" "$index/documents.faiss" "$index/metadata.json" "$backup/"
  printf '교체 전 백업: %s\n' "$backup"

  docker stop "$backend"
  if cp -- "$fix/chunks.json" "$processed/" &&
     cp -- "$fix/documents.faiss" "$fix/metadata.json" "$index/" &&
     docker start "$backend"; then
    printf '수정 인덱스 반영 완료\n'
  else
    cp -p -- "$backup/chunks.json" "$processed/"
    cp -p -- "$backup/documents.faiss" "$backup/metadata.json" "$index/"
    docker start "$backend"
    exit 1
  fi
)
```

프런트엔드의 헬스와 실제 답변을 확인합니다. `frontend_url`에는 환경에서 사용 중인 프런트엔드 주소를 넣습니다.

```bash
read -r -p '프런트엔드 URL: ' frontend_url
curl -fsS --retry 15 --retry-delay 3 --retry-all-errors --max-time 5 "$frontend_url/api/health"
printf '\n'

for question in '인턴' '인턴제도' '화성 우주선 주차 규정'; do
  body="$(python3 -c 'import json,sys; print(json.dumps({"question": sys.argv[1]}))' "$question")"
  curl -fsS --max-time 90 \
    -H 'Content-Type: application/json; charset=utf-8' \
    --data-binary "$body" "$frontend_url/api/chat" |
    python3 -c 'import json,sys; r=json.load(sys.stdin); print(r["answer"]); print("출처:", [(s["document"], s["article"]) for s in r["sources"]])'
done
```

운영 경로와 백업 역할을 구분합니다. `data/index_org`와 `data/processed_org`는 3,655개 조항의 초기 백업입니다. `data/search-fix.*/before.*`는 인턴 수정 직전의 5,812개 조항 백업입니다. 작업 폴더를 정리하기 전에 세 파일이 운영 경로와 일치하는지 확인하고, 보관할 백업을 별도 위치에 복사합니다.

```bash
cmp "$rag_fix/chunks.json" data/processed/chunks.json &&
  cmp "$rag_fix/documents.faiss" data/index/embeddinggemma-2/documents.faiss &&
  cmp "$rag_fix/metadata.json" data/index/embeddinggemma-2/metadata.json
```

백업 보관 여부를 결정한 뒤 삭제할 폴더 이름을 확인합니다. 아래 명령은 선택한 백업만 대상으로 하고, 재귀 삭제 전 확인을 받습니다.

```bash
rm -rI -- "$HOME/chat-bot-gemma-docker/data/index_org" \
           "$HOME/chat-bot-gemma-docker/data/processed_org"
```

수정안 작업 폴더의 교체 직전 백업까지 정리할 경우, 실제 폴더명을 지정하고 세 파일을 비교합니다.

```bash
read -r -p '삭제할 search-fix 폴더의 절대 경로: ' cleanup
case "$cleanup" in
  "$HOME/chat-bot-gemma-docker/data/search-fix."[[:alnum:]][[:alnum:]][[:alnum:]][[:alnum:]][[:alnum:]][[:alnum:]])
    cmp "$cleanup/chunks.json" data/processed/chunks.json &&
      cmp "$cleanup/documents.faiss" data/index/embeddinggemma-2/documents.faiss &&
      cmp "$cleanup/metadata.json" data/index/embeddinggemma-2/metadata.json &&
      rm -rI -- "$cleanup"
    ;;
  *) printf 'search-fix 작업 폴더 경로를 확인하세요.\n' ;;
esac
```

## 6. Linux 패키지 설치 이력과 제거

서버에서 설치 대상으로 지정한 패키지는 `poppler-utils`, `tesseract-ocr`, `tesseract-ocr-kor`, `tesseract-ocr-eng`, `python3-pypdf`입니다. `Install:` 항목을 읽으면 그날 추가된 패키지와 자동 설치 의존성을 확인할 수 있습니다.

```bash
sudo zcat -f /var/log/apt/history.log* |
  awk -v day='2026-12-11' '
    BEGIN { RS=""; ORS="\n\n" }
    index($0, "Start-Date: " day) && /(^|\n)Install:/ { print }
  '
```

다음 PDF 갱신에도 `pdftotext`를 쓸 경우 `poppler-utils`를 보관합니다. 제거가 필요한 패키지는 먼저 모의 실행으로 목록을 확인합니다. `-y`를 생략해 실제 제거 전에 다시 목록을 확인할 수 있습니다.

```bash
sudo apt-get -s remove tesseract-ocr tesseract-ocr-kor tesseract-ocr-eng python3-pypdf
sudo apt-get remove tesseract-ocr tesseract-ocr-kor tesseract-ocr-eng python3-pypdf
sudo apt-get -s autoremove
```

`autoremove` 후보에는 이전부터 남아 있던 패키지도 들어갈 수 있습니다. 이번 작업에서 새로 설치된 의존성과 대조한 뒤 제거 여부를 결정합니다.

## 다음 문서 추가 시

새 문서만 임베딩하는 증분 갱신을 구현하면 기존의 5,726개 벡터와 인턴 검색 보정 결과를 재사용할 수 있습니다. 그때도 FAISS 벡터 순서와 `chunks.json`·`metadata.json`의 조항 순서를 일치시키고, 갱신 후 Gemma 백엔드에서 새 인덱스를 다시 읽습니다.
