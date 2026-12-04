FROM python:3.14-slim
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /uvx /bin/

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --no-install-project --no-dev --locked
COPY src ./src
COPY alembic ./alembic
COPY alembic.ini ./
COPY README.md ./
RUN uv sync --no-dev --locked

ENV PATH="/app/.venv/bin:$PATH"
CMD ["uvicorn", "taskflow.main:app", "--port", "8000", "--host", "0.0.0.0"]