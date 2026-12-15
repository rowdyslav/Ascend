FROM python:3.14.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    VIRTUAL_ENV=/opt/venv \
    UV_LINK_MODE=copy \
    UV_NO_DEV=1 \
    UV_PYTHON_DOWNLOADS=0 \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONPATH=/app \
    FLET_ASSETS_DIR=/app/assets \
    ASCEND_API_URL=https://backend-five-swart-37.vercel.app

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project

COPY app ./app
COPY assets ./assets
COPY scripts ./scripts
COPY build.sh ./build.sh

EXPOSE 8550
CMD ["flet", "run", "--web", "--recursive", "--port", "8550", "--host", "0.0.0.0", "app/main.py"]
