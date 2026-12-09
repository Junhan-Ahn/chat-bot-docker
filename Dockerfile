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

FROM base AS frontend

WORKDIR /app/frontend
COPY frontend/server.py frontend/index.html frontend/document.html frontend/app.js frontend/styles.css ./
COPY frontend/assets/ ./assets/
USER 1000:1000
EXPOSE 8080
CMD ["python", "server.py"]
