# One file for both programs: `server` (application and web apps) and `worker` (3D imports and photos).
# What they are built on is named down to the last byte, so a real server gets just what was tried before.
# Dependabot proposes newer ones.

FROM node:22-slim@sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e AS web
WORKDIR /build/web
RUN npm install --global pnpm@10.28.0
COPY web/ ./
RUN pnpm install --frozen-lockfile && pnpm run build

FROM python:3.13.18-slim-bookworm@sha256:e7eb637a371cde6969075753238611dfda78dc9eeea4b5790708ebf4f1addee7 AS python
RUN pip install --no-cache-dir uv==0.11.32
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never

FROM python AS server-packages
WORKDIR /app/server
COPY server/pyproject.toml server/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY server/ ./
RUN uv sync --locked --no-dev

# The larger image brings a compiler, which one package of the worker needs. It stays behind.
FROM python:3.13.18-bookworm@sha256:13fd93ea124518ab0c504b2eabd13e11d22706a958c82c0091b0399f22c2f82f AS worker-packages
RUN pip install --no-cache-dir uv==0.11.32
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app/worker
COPY worker/pyproject.toml worker/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY worker/ ./
RUN uv sync --locked --no-dev

FROM python:3.13.18-slim-bookworm@sha256:e7eb637a371cde6969075753238611dfda78dc9eeea4b5790708ebf4f1addee7 AS base
RUN useradd --uid 10001 --create-home wellspace && install -d -o wellspace \
  /data /data/jobs /data/originals /data/places /data/exchange /data/exchange/incoming /data/exchange/cleaned /data/files
COPY contracts/ /app/contracts/
ENV PYTHONUNBUFFERED=1 WELLSPACE_CONTRACTS=/app/contracts WELLSPACE_DATA=/data

FROM base AS worker
COPY --from=worker-packages /app/worker /app/worker
WORKDIR /app/worker
USER wellspace
ENTRYPOINT ["/app/worker/.venv/bin/wellspace-worker", "/data/jobs"]

FROM base AS server
COPY --from=server-packages /app/server /app/server
COPY --from=web /build/web/apps/survey/dist /app/web/apps/survey/dist
COPY --from=web /build/web/apps/studio/dist /app/web/apps/studio/dist
ENV PATH=/app/server/.venv/bin:$PATH WELLSPACE_WEB=/app/web/apps WELLSPACE_EXAMPLES=/app/examples
COPY examples/ /app/examples/
WORKDIR /app/server
USER wellspace
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"]
CMD ["gunicorn", "wellspace.config.wsgi", "--bind", "0.0.0.0:8000", "--access-logfile", "-"]
