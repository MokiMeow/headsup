# HeadsUp hosted engine: the real briefing server over the saved Django graph (read-only).
# Built as a Hugging Face Docker Space; any container host works. See deploy/engine/README.md.
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

# SelfGraph at the same commit every saved run used (eval/manifest.json).
ARG SELFGRAPH_COMMIT=02bf095e20319c4a325d65ba4d81d06a5478aeeb
RUN pip install --no-cache-dir "selfgraph[code] @ git+https://github.com/hydra-db/selfgraph@${SELFGRAPH_COMMIT}"

RUN useradd -m -u 1000 app
WORKDIR /app
COPY --chown=app headsup ./headsup
COPY --chown=app ui ./ui
COPY --chown=app eval/results ./eval/results
COPY --chown=app data/headsup.sqlite ./data/headsup.sqlite
RUN mkdir -p data/cache && chown -R app:app /app
USER app

# Build the startup snapshot now, so the container answers within seconds of starting.
RUN python -m headsup.web --store sqlite --prepare

ENV HEADSUP_HOST=0.0.0.0 PORT=7860 \
    HEADSUP_ALLOW_ORIGINS=https://headsup-graph.vercel.app
EXPOSE 7860
CMD ["python", "-m", "headsup.web", "--store", "sqlite"]
