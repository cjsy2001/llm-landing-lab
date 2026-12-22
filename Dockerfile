# hrbot API image (research.md R-06): multi-stage, non-root (UID 10001), no tools added to the
# runtime stage. It runs with a read-only root filesystem, no capabilities and no-new-privileges:
#   docker run --rm --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges \
#     -p 8000:8000 hrbot:dev
#
# Both base images are build args. A PR build uses the pinned tags below; the deploy build passes
# each one by digest (`--build-arg PYTHON_IMAGE=python:3.12.16-slim-trixie@sha256:...`), and the
# references that were used are written to the image labels.
#
# The index is baked in: build it first (`make ingest`), so that data/index/ holds
# hr-<provider>.sqlite. The build fails if data/index/ is missing.
ARG PYTHON_IMAGE=python:3.12.16-slim-trixie
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.13.7

# `COPY --from` takes no build arg, so the uv image gets a stage name.
FROM ${UV_IMAGE} AS uv

FROM ${PYTHON_IMAGE} AS builder
COPY --from=uv /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_NO_CACHE=1
WORKDIR /app
# Dependencies first, so a source change does not rebuild this layer.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
# README.md is the package's `readme` and hatchling reads it at build time.
COPY README.md ./
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

FROM ${PYTHON_IMAGE}
ARG PYTHON_IMAGE
ARG UV_IMAGE
LABEL org.opencontainers.image.title="hrbot" \
      org.opencontainers.image.source="https://github.com/cjsy2001/llm-landing-lab" \
      org.opencontainers.image.base.name="${PYTHON_IMAGE}" \
      io.github.cjsy2001.llm-landing-lab.uv-image="${UV_IMAGE}"
# Security updates that Debian has published but the base image tag does not carry yet (the
# Trivy gate fails on a HIGH or CRITICAL finding that has a fix). It upgrades installed packages
# only and adds none.
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*
RUN groupadd --gid 10001 hrbot \
    && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /app --shell /usr/sbin/nologin hrbot
WORKDIR /app
# Root owns the code and the index; UID 10001 can read them and write nothing.
COPY --from=builder /app/.venv /app/.venv
COPY data/index/ /app/data/index/
COPY data/mock_hr/ /app/data/mock_hr/
ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "hrbot.api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
