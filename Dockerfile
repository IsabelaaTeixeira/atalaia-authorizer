FROM ghcr.io/astral-sh/uv:0.14.0 AS uv

FROM python:3.13.18-slim AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache
COPY src src
RUN uv sync --locked --no-dev --no-editable --no-cache

FROM python:3.13.18-slim
# The service never installs packages, and pip carries its own copies of vulnerable libraries.
RUN python -m pip uninstall --yes --quiet --root-user-action=ignore pip
COPY --from=build /app/.venv /app/.venv
ARG VERSION=dev
ENV VERSION=${VERSION} PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER 65532:65532
EXPOSE 8081
ENTRYPOINT ["python", "-m", "authorizer"]
