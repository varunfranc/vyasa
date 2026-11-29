# One image, three processes: api | worker | agent (selected by the container command).
FROM python:3.12-slim-bookworm AS base

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

# ffmpeg: WhatsApp voice notes must be OGG/Opus; inbound notes are converted for speech-to-text.
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.11.19 /uv /usr/local/bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
COPY migrations ./migrations
COPY alembic.ini ./
RUN uv sync --frozen --no-dev

# Silero VAD weights are downloaded at build time so agent cold starts stay fast.
RUN uv run --no-sync python -c "from livekit.plugins import silero; silero.VAD.load()" || true

# Code stays root-owned and read-only to the app user (a recursive chown would duplicate the venv layer).
RUN useradd --uid 10001 --create-home vyasa && mkdir -p /data/media && chown vyasa /data/media
USER vyasa
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000 8081
CMD ["vyasa-api"]
