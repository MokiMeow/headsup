# Hosted engine

https://headsup-graph.vercel.app runs the real engine: the same server as `python -m headsup.web`, over the saved
Django graph (`data/headsup.sqlite`), read-only and with no LLM. Any task typed on the Pre-flight page is briefed
live; nothing is replayed.

## How it is deployed (Vercel, free plan)

```
python scripts/build_vercel.py            # dist/vercel: ui/ plus the engine function
cd dist/vercel && vercel deploy --prod
```

- `deploy/vercel/api/engine.py` is a Python function that serves `/api/status`, `/api/brief` and `/api/results`
  with `headsup.web`'s handler. The site and the engine share one origin, so no CORS is needed.
- The graph ships gzipped (each uploaded file must be under 100 MB) and is unpacked to `/tmp` on a cold start,
  about a second. The startup snapshot from `data/cache/` ships with it, so the engine answers in about two
  seconds from cold and in tens of milliseconds warm.
- The full node count shown by the local UI is skipped (`Engine(counts=False)`); it takes about a minute and
  does not change any briefing.

## What the server adds for hosting (`headsup/web.py`)

- A per-address limit of 20 briefings a minute (HTTP 429 after that), and `max` clamped to 1 to 10.
- `--host` / `PORT`, and `--allow-origin` / `HEADSUP_ALLOW_ORIGINS` for an engine on another origin (CORS headers
  go only to those origins).
- `--prepare` builds the startup snapshot and exits.

The page reads an optional engine address from `<meta name="headsup-api">` in `ui/index.html`; empty means the
same origin. If the engine is slow to answer, the examples show recorded briefings until it responds.

## Other hosts

`deploy/engine/Dockerfile` builds the same engine as a container (about 400 MB of memory):

```
docker build -f deploy/engine/Dockerfile -t headsup-engine .
docker run -p 7860:7860 headsup-engine
```
