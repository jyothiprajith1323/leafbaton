FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir . && useradd --create-home app && mkdir -p /data/vault /data/projects && chown -R app /data
USER app
ENV XDG_STATE_HOME=/data/state
RUN leafbaton init --yes --vault /data/vault --root /data/projects
ENTRYPOINT ["leafbaton"]
CMD ["mcp"]
