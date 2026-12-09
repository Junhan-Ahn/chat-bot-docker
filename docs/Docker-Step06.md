# Docker Step 06 — 포트를 분리하고 서버 IPv4로 직접 접속

최종 배치는 서버의 물리 IPv4 `18080`을 프런트엔드에, 서버의 `127.0.0.1:18000`을 백엔드에 연결합니다. 컨테이너 내부에서는 프런트엔드 `8080`과 백엔드 `8000`을 사용합니다. 기존 서비스의 호스트 포트는 `8000`, `8001`, `8002`, `8443`이었습니다.

## 1. Windows PowerShell에서 서버 접속 준비

`Invoke-ChatbotServer`는 인용부호가 들어 있는 Linux 명령을 SSH로 전달합니다. 같은 PowerShell 창에서 다음 단계까지 사용합니다.

```powershell
$linuxServer = Read-Host 'SSH 계정@서버'
$sshPort = Read-Host 'SSH 포트 (기본 22)'
if (-not $sshPort) { $sshPort = '22' }

function Invoke-ChatbotServer {
    param(
        [Parameter(Mandatory = $true)][string]$Script,
        [string[]]$ServerArguments = @(),
        [switch]$Interactive
    )
    $encodedArguments = foreach ($argument in $ServerArguments) {
        if ($argument -notmatch '^[0-9.]+$') { throw '서버 인수에는 IPv4 주소만 사용할 수 있습니다.' }
        "'$argument'"
    }
    $text = ($Script -replace '\r\n', [string][char]10) + [char]10
    $payload = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($text))
    $remoteCommand = "printf '%s' '$payload' | base64 -d | bash -e -s -- $($encodedArguments -join ' ')"
    if ($Interactive) {
        ssh -t -p $sshPort $linuxServer $remoteCommand
    } else {
        ssh -T -p $sshPort $linuxServer $remoteCommand
    }
    if ($LASTEXITCODE -ne 0) { throw "서버 명령이 종료 코드 $LASTEXITCODE 로 끝났습니다." }
}
```

## 2. 포트를 분리하고 루프백에서 확인

처음 적용할 때 `18000`과 `18080`이 사용 가능한지 확인합니다. 이미 적용했다면 `docker ps`에서 점유 컨테이너를 확인합니다.

```powershell
Invoke-ChatbotServer "ss -H -ltn '( sport = :18000 or sport = :18080 )'"
```

백엔드의 검사 포트를 서버 루프백에 연결하는 Compose 파일을 작성합니다.

```powershell
Invoke-ChatbotServer @'
cd ~/chat-bot-docker
cat > compose.ports.yaml <<'YAML'
services:
  backend:
    ports:
      - "127.0.0.1:18000:8000"
YAML
'@
```

프런트엔드 호스트 포트를 `18080`으로 지정하고 두 서비스를 기동합니다.

```powershell
Invoke-ChatbotServer @'
cd ~/chat-bot-docker
CHATBOT_HTTP_PORT=18080 CHATBOT_UID="$(id -u)" CHATBOT_GID="$(id -g)" docker compose -f compose.yaml -f compose.gpu.yaml -f compose.ports.yaml up -d --no-build --pull never --wait --wait-timeout 240
'@
```

두 포트에서 모델 상태를 각각 확인합니다.

```powershell
Invoke-ChatbotServer 'curl -fsS http://127.0.0.1:18000/health'
Invoke-ChatbotServer 'curl -fsS http://127.0.0.1:18080/api/health'
```

## 3. 물리 IPv4와 접근 범위 확인

서버의 물리 인터페이스에 할당된 IPv4를 찾습니다.

```powershell
Invoke-ChatbotServer 'ip -br -4 addr show scope global'
$physicalAddress = [ipaddress](Read-Host 'Ubuntu 물리 인터페이스의 IPv4')
if ($physicalAddress.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork) { throw 'IPv4 주소를 입력하세요.' }
$serverIp = $physicalAddress.IPAddressToString
```

초기 검토에서는 SSH 출발지와 Docker 방화벽을 확인했습니다. 최종 요구사항은 접속 가능한 모든 사용자에게 프런트엔드 포트를 제공하는 방식으로 확정했습니다.

```powershell
Invoke-ChatbotServer 'printf "%s\n" "${SSH_CONNECTION%% *}"'
Invoke-ChatbotServer 'sudo iptables -S DOCKER-USER' -Interactive
Invoke-ChatbotServer 'sudo iptables -S FORWARD' -Interactive
```

초기 검토 중 **특정 PC에만 허용하는 규칙을 실제로 추가했을 때만**, 아래 명령으로 그 규칙을 정리합니다. 이전에 그 규칙에 적었던 PC IPv4를 입력합니다.

```powershell
$oldAddress = [ipaddress](Read-Host '이전에 허용 규칙에 넣었던 PC IPv4')
if ($oldAddress.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork) { throw 'IPv4 주소를 입력하세요.' }

Invoke-ChatbotServer -Interactive -ServerArguments @($serverIp, $oldAddress.IPAddressToString) -Script @'
server_ip="$1"
old_browser_ip="$2"
iface="$(ip -o -4 addr show | awk -v ip="$server_ip" '{ split($4, a, "/"); if (a[1] == ip) { print $2; exit } }')"
test -n "$iface"
rule=(-i "$iface" -p tcp ! -s "$old_browser_ip/32" -m conntrack --ctdir ORIGINAL --ctorigdst "$server_ip" --ctorigdstport 18080 -j DROP)
if sudo iptables -C DOCKER-USER "${rule[@]}" 2>/dev/null; then
    sudo iptables -D DOCKER-USER "${rule[@]}"
fi
'@
```

## 4. 프런트엔드를 물리 IPv4에 연결

서버 쪽 `compose.yaml`의 프런트엔드 포트 매핑을 물리 IPv4의 `18080`으로 바꿉니다. 이 주소로 접근 가능한 사용자가 챗봇의 답변과 출처 문서 조회 기능을 사용할 수 있습니다.

```powershell
Invoke-ChatbotServer -ServerArguments @($serverIp) -Script @'
cd ~/chat-bot-docker
server_ip="$1"
sed -i 's|127\.0\.0\.1:\${CHATBOT_HTTP_PORT:-8080}:8080|'"$server_ip"':18080:8080|' compose.yaml
grep -nF "$server_ip:18080:8080" compose.yaml
'@
```

변경한 매핑을 확인한 뒤 프런트엔드만 다시 기동합니다.

```powershell
Invoke-ChatbotServer 'cd ~/chat-bot-docker && docker compose -f compose.yaml -f compose.gpu.yaml -f compose.ports.yaml up -d --no-deps --no-build --pull never --wait --wait-timeout 60 frontend'
```

```powershell
Invoke-ChatbotServer 'docker ps'
```

## 5. Windows에서 직접 접속

```powershell
$baseUrl = "http://${serverIp}:18080"
Invoke-RestMethod "$baseUrl/api/health"
```

```powershell
Start-Process "$baseUrl/"
```

## 2026-12-09 실행 기록

포트를 분리했을 때 두 컨테이너가 모두 `Healthy`였고, 두 상태 API에서 `model_loaded=true`를 확인했습니다. 이후 물리 IPv4의 `18080`으로 프런트엔드만 다시 기동했습니다. Windows 브라우저에서 SSH 터널 없이 직접 접속했고, 백엔드의 호스트 연결은 `127.0.0.1:18000`이었습니다.
