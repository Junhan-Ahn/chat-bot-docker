FROM python:3.11-slim-bookworm AS base

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

FROM base AS backend-build

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential cmake ninja-build \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
COPY requirements-docker.txt /tmp/requirements-docker.txt
ENV CMAKE_ARGS="-DGGML_NATIVE=OFF -DGGML_CUDA=OFF"

RUN /opt/venv/bin/pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu 'torch==2.15.0+cpu' \
    && /opt/venv/bin/pip install --no-cache-dir --no-binary llama-cpp-python -r /tmp/requirements-docker.txt \
    && /opt/venv/bin/pip check

FROM base AS backend

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=backend-build /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" HOME=/tmp HF_HUB_OFFLINE=1

RUN python -c "from llama_cpp import Llama; import fastapi, uvicorn, faiss, sentence_transformers, torch; assert torch.version.cuda is None"

WORKDIR /app
COPY app/ ./app/
USER 1000:1000
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM nvidia/cuda:12.8.1-runtime-ubuntu24.04 AS backend-gpu

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates python3 python3-venv libgomp1 \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" HOME=/tmp HF_HUB_OFFLINE=1 \
    PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

COPY requirements-docker.txt /tmp/requirements-docker.txt
RUN --mount=type=secret,id=docker_build_ca \
    if [ -s /run/secrets/docker_build_ca ]; then \
        cat /etc/ssl/certs/ca-certificates.crt /run/secrets/docker_build_ca > /tmp/pip-ca-bundle.pem; \
        export PIP_CERT=/tmp/pip-ca-bundle.pem; \
    fi \
    && python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu 'torch==2.15.0+cpu' \
    && python -m pip install --no-cache-dir -r /tmp/requirements-docker.txt \
       'llama-cpp-python @ https://github.com/abetlen/llama-cpp-python/releases/download/v0.3.16-cu124/llama_cpp_python-0.3.16-cp312-cp312-linux_x86_64.whl' \
    && python -m pip check \
    && rm -f /tmp/pip-ca-bundle.pem

WORKDIR /app
COPY app/ ./app/
USER 1000:1000
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM base AS frontend

WORKDIR /app/frontend
COPY frontend/server.py frontend/index.html frontend/document.html frontend/app.js frontend/styles.css ./
COPY frontend/assets/ ./assets/
USER 1000:1000
EXPOSE 8080
CMD ["python", "server.py"]
