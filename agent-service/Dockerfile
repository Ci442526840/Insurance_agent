FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PIP_INDEX_URL=https://mirrors.cloud.tencent.com/pypi/simple \
    PIP_TIMEOUT=120 \
    PIP_RETRIES=15 \
    UV_HTTP_TIMEOUT=180 \
    UV_RETRIES=15

WORKDIR /app

RUN pip install --no-cache-dir uv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY app ./app
COPY data ./data
COPY scripts ./scripts

EXPOSE 8001

CMD ["/opt/venv/bin/python", "-m", "app.main"]
