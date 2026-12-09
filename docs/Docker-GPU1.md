# NVIDIA L4 GPU 1번 배포 변경 기록

Ubuntu 26 서버에서 두 개의 L4와 호스트 CUDA가 동작합니다. 챗봇의 Llama 추론을 호스트 GPU 1번에 연결하는 백엔드 구성을 추가했습니다. 프런트엔드는 화면을 제공하고 그 백엔드에 요청을 전달합니다.

## 변경 위치와 내용

| 파일 | 변경 내용 |
| --- | --- |
| [app/main.py](../app/main.py) | `lifespan`에서 `CHATBOT_N_GPU_LAYERS`를 읽어 Llama에 전달합니다. 기본값은 `0`이며, GPU를 요청한 설정에서 llama.cpp가 GPU를 사용할 수 없으면 시작 오류를 냅니다. |
| [Dockerfile](../Dockerfile) | `backend-gpu` 대상을 추가했습니다. CUDA 12.8.1 런타임 이미지의 Python 3.12에 llama-cpp-python 0.3.16 CUDA 12.4 Linux wheel을 설치합니다. 문서 임베딩용 PyTorch에는 CPU wheel을 사용합니다. BuildKit 시크릿에 검증된 빌드용 CA를 전달할 수 있습니다. |
| [compose.gpu.yaml](../compose.gpu.yaml) | `backend-gpu`를 사용하고 `device_ids: ["1"]`과 `CHATBOT_N_GPU_LAYERS=-1`을 지정합니다. `-1`은 Llama 모델 레이어 전체를 GPU로 오프로딩합니다. 백엔드와 프런트엔드의 Linux AMD64 이미지 태그도 지정합니다. |
| [Docker-Step02.md](Docker-Step02.md) | Windows에서 GPU 배포 이미지를 빌드하고 `docker image save`로 저장하는 PowerShell 명령을 기록했습니다. |
| [Docker-Step03.md](Docker-Step03.md) | 이미지 tar, 체크섬, Compose 파일과 별도 모델·문서 데이터의 전송 명령을 기록했습니다. |
| [Docker-Step04.md](Docker-Step04.md) | PowerShell의 SSH 명령으로 Ubuntu에서 이미지를 불러오고, 장치를 검사한 뒤 `--no-build --pull never`로 기동하도록 기록했습니다. |
| [Docker-Step05.md](Docker-Step05.md) | GPU UUID 일치와 백엔드 프로세스의 GPU 메모리 사용을 확인하는 명령을 추가했습니다. |
| [Docker-GPU1.md](Docker-GPU1.md) | 이 변경 목록과 서버 적용 절차를 기록했습니다. |

`device_ids`는 호스트에서 장치를 고릅니다. 컨테이너의 번호 표시는 달라질 수 있으므로 호스트의 GPU 1번 UUID와 컨테이너에서 보이는 UUID를 비교합니다. [Docker Compose GPU 설정](https://docs.docker.com/compose/how-tos/gpu-support/)

## 적용 순서

1. Windows의 Linux 컨테이너 엔진에서 두 이미지를 빌드하고 저장합니다. [Step 02](Docker-Step02.md)
2. 이미지 tar와 Compose 파일, 필요한 모델·검색 데이터를 서버로 전송합니다. [Step 03](Docker-Step03.md)
3. Ubuntu에서 이미지를 불러오고 GPU 1번으로 실행합니다. [Step 04](Docker-Step04.md)
4. 모델 준비 상태와 초기 SSH 터널 접속을 확인합니다. [Step 05](Docker-Step05.md)
5. 기존 포트를 피해 서버 물리 IPv4로 직접 접속할 수 있게 설정합니다. [Step 06](Docker-Step06.md)
6. 기존 Docker 서비스의 상태와 GPU UUID, 백엔드 PID를 대조합니다. [Step 07](Docker-Step07.md)

호스트 CUDA는 동작을 확인했습니다. 불러온 이미지에서 장치 전달 검사에 실패하면 [NVIDIA Container Toolkit의 Docker 런타임 설정](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html)을 확인합니다.

## 검증 상태

로컬에서 Compose 대상, 장치 예약, 앱의 레이어 설정과 GPU 사용 불가 시 시작 오류를 검사했습니다. Windows에서 두 Linux 이미지를 빌드해 배포용 tar로 저장했습니다. [Step 02](Docker-Step02.md)에 빌드 및 저장 기록을 추가했습니다. Ubuntu 서버에서 챗봇을 기동하고 GPU 1번과 백엔드 PID가 일치하는 것을 확인했습니다. 최종 상태는 [Step 07](Docker-Step07.md)에 기록했습니다.


## 2026-12-09 서버 구성 변경

Ubuntu 서버에 `compose.ports.yaml`을 추가하고 서버의 `compose.yaml`에서 프런트엔드 수신 주소를 물리 IPv4의 `18080`으로 조정했습니다. 재현 명령은 [Step 06](Docker-Step06.md)에서 확인합니다.
