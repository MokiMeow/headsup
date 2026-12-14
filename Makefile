# HeadsUp: every number in the README comes from `make eval`.
# STORE=hydradb (default, needs the node from docs/hydradb.md) or STORE=sqlite.
# On Windows without make, run eval.ps1 (same steps).

PY ?= $(if $(wildcard .venv/Scripts/python.exe),.venv/Scripts/python.exe,.venv/bin/python)
STORE ?= hydradb

.PHONY: setup data index eval eval-l1 eval-l2 eval-agents ui replay

setup:
	python -m venv .venv
	$(PY) -m pip install -e "vendor/selfgraph[code,mcp]" rank_bm25 fastembed numpy asgiref sqlparse

data:  ## pinned checkouts listed in eval/manifest.json
	$(PY) scripts/fetch_data.py

index:  ## code graph + PR Change nodes into the chosen store
	$(PY) scripts/index_django.py --store $(STORE)
	$(PY) scripts/ingest_changes.py --store $(STORE)

eval: eval-l1 eval-l2

eval-l1:  ## Layer 1: retrieval, no LLM, about 3 minutes
	$(PY) eval/run_layer1.py --store $(STORE)

eval-l2:  ## Layer 2: re-grade the saved agent diffs (no LLM) and print the table
	$(PY) eval/run_layer2.py regrade
	$(PY) eval/run_layer2.py report

eval-agents:  ## Layer 2 from scratch: rebuild briefings, then 36 Codex runs (Codex CLI + ChatGPT plan)
	$(PY) eval/run_layer2.py prepare --store $(STORE)
	$(PY) eval/run_layer2.py run
	$(PY) eval/run_layer2.py report

ui:
	$(PY) -m headsup.web --store $(STORE)

replay:
	$(PY) -m headsup.web --store $(STORE) --export ui/replay.json
