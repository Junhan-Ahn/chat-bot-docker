# Docker Step 05 — 챗봇과 출처 동작 확인

[Step 04](Docker-Step04.md)에서 두 컨테이너가 `healthy`로 표시된 다음 실행합니다. 시작 단계에서는 모델 준비를, 아래 검증에서는 질의 응답과 문서 조회까지 확인합니다.

## 1. Linux 셸에서 HTTP 확인

```bash
cd "$HOME/chat-bot-docker"
export COMPOSE_FILE=compose.yaml:compose.gpu.yaml
curl -fsS "http://127.0.0.1:${CHATBOT_HTTP_PORT:-8080}/api/health"
```

`model_loaded`가 `true`이면 프런트엔드 프록시를 거쳐 FastAPI에 연결된 상태입니다. 새 SSH 창에서 호스트 포트를 바꿔 기동했던 경우, 먼저 `export CHATBOT_HTTP_PORT=8081`처럼 실제 사용한 포트를 설정합니다.

## 2. Linux 셸에서 GPU 1번 확인

```bash
host_gpu="$(nvidia-smi -i 1 --query-gpu=uuid --format=csv,noheader)"
container_gpu="$(docker compose exec -T backend nvidia-smi --query-gpu=uuid --format=csv,noheader)"
test -n "$host_gpu" && test "$host_gpu" = "$container_gpu" && printf 'GPU1_UUID_OK\n'
nvidia-smi -i 1 --query-compute-apps=pid,process_name,used_gpu_memory --format=csv
docker compose top backend
```

`GPU1_UUID_OK`는 백엔드에 보이는 GPU가 호스트 GPU 1번과 일치한다는 뜻입니다. GPU 프로세스 목록의 PID와 백엔드 Python PID를 대조해 모델의 GPU 메모리 사용을 확인합니다.

## 3. Linux 셸에서 질문과 출처 검사

아래 검사는 컨테이너 안의 프런트엔드로 질문을 보내고, 응답에 나온 첫 번째 출처의 본문을 조회합니다. 질문에 답변이 있고 출처 문서에서 조항을 조회할 수 있으면 `CHAT_AND_DOCUMENT_OK`가 표시됩니다.

```bash
docker compose exec -T frontend python - <<'PY'
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

base = "http://127.0.0.1:8080"
question = {"question": "질병으로 장기간 출근할 수 없을 때"}
request = Request(
    base + "/api/chat",
    data=json.dumps(question, ensure_ascii=False).encode("utf-8"),
    headers={"Content-Type": "application/json; charset=utf-8"},
)
with urlopen(request, timeout=185) as response:
    chat = json.load(response)

assert chat["answer"].strip() and chat["sources"]
source = chat["sources"][0]["document"]
query = urlencode({"source": source})
with urlopen(base + "/api/document?" + query, timeout=10) as response:
    document = json.load(response)

assert document["document"] == source and document["sections"]
print("CHAT_AND_DOCUMENT_OK")
PY
```

## 4. Windows 브라우저에서 확인

Compose가 프런트엔드를 Linux 서버의 루프백에 연결하므로 Windows에서 확인할 때는 별도 PowerShell 창에 SSH 터널을 엽니다. Step 03의 서버 계정과 SSH 포트를 사용하세요. Linux 호스트 포트를 바꿨다면 연결 문자열의 마지막 포트도 그 값으로 바꿉니다.

```powershell
$linuxServer = Read-Host 'SSH 계정@서버'
$sshPort = Read-Host 'SSH 포트 (기본 22)'
if (-not $sshPort) { $sshPort = '22' }
ssh -p $sshPort -N -o ExitOnForwardFailure=yes -L 8080:127.0.0.1:8080 $linuxServer
```

터널이 열린 동안 Windows 브라우저에서 `http://127.0.0.1:8080/`을 열고 질문, 답변, 출처 링크를 확인합니다. Windows의 `8080`이 이미 사용 중이면 포워딩 문자열의 첫 포트를 `18080`으로 바꾸고 브라우저에서 `http://127.0.0.1:18080/`으로 접속합니다.

서버 응답 및 브라우저 검증 결과는 실제 Linux 서비스 확인 후 기록합니다.
