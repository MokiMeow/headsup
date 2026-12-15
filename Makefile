# PowerShell 5.1 uses the same commands via eval.ps1. See docs/reproduce.md.
.DEFAULT_GOAL := eval
.NOTPARALLEL:
PYTHON ?= python
ifeq ($(OS),Windows_NT)
PY ?= .venv/Scripts/python.exe
else
PY ?= .venv/bin/python
endif
STORE ?= sqlite
SHARDS ?= 2
export STORE SHARDS
export PYTHONUTF8 := 1

.PHONY: setup data index eval layer5 layer6 eval-fresh eval-fresh-l6 verify live ui parity parity-check test diagrams
setup: data
	"$(PYTHON)" -m venv .venv
	"$(PY)" -m pip install -e "vendor/selfgraph[code,mcp]" -r requirements.txt

data verify:
	"$(PYTHON)" -B scripts/fetch_data.py $@

# eval replays saved runs. layer5 and layer6 replay just that report.
# Only eval-fresh (Layers 1 to 4) and eval-fresh-l6 request inference.
index layer5 layer6 eval-fresh eval-fresh-l6 live ui:
	"$(PY)" -B scripts/fetch_data.py $@

# eval = the original replay driver, then every later result (replications, held-out, ablation, speed, parity)
# recomputed from committed raw files; non-zero exit if any published number differs.
eval:
	"$(PY)" -B scripts/fetch_data.py eval
	"$(PY)" -B scripts/verify_results.py

# HydraDB vs SQLite on the frozen 50-task Layer 6 subset. parity builds missing contexts (HydraDB node required);
# parity-check only compares. Both exit non-zero on any mismatch.
parity:
	"$(PY)" -B scripts/parity.py
parity-check:
	"$(PY)" -B scripts/parity.py --check

test:
	"$(PY)" -B -m pytest -q -p no:cacheprovider tests

# Redraw docs/diagrams from the saved results (PNG step needs Playwright with Chrome)
diagrams:
	"$(PY)" -B scripts/make_diagrams.py
	"$(PY)" -B scripts/build_diagrams_page.py
	-"$(PY)" -B scripts/render_diagrams.py
