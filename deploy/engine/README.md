# Hosted engine

The site at https://headsup-graph.vercel.app is static. Typed tasks are answered by this engine: the same
`python -m headsup.web` server you run locally, over the saved Django graph (`data/headsup.sqlite`), with no LLM.
It only reads the graph.

What the hosted mode adds to `headsup/web.py`:

- `--host` / `PORT` to listen on a container port.
- `--allow-origin` / `HEADSUP_ALLOW_ORIGINS`: browsers on these origins may call the API (CORS). No other origin gets
  CORS headers.
- A per-address limit of 20 briefings a minute (HTTP 429 after that), and `max` clamped to 1 to 10.
- `--prepare` builds the startup snapshot at image build time, so a fresh container answers in seconds.

The page reads the engine address from `<meta name="headsup-api">` in `ui/index.html`. While the engine is asleep
or starting, the examples show recorded briefings and a typed task waits for the engine.

## Build

The image needs the repo's `headsup/`, `ui/`, `eval/results/` and `data/headsup.sqlite` (built by `make index`).

```
docker build -f deploy/engine/Dockerfile -t headsup-engine .
docker run -p 7860:7860 headsup-engine
curl -s localhost:7860/api/status
```

It is deployed as a Hugging Face Docker Space; any container host with about 1 GB of memory works.
