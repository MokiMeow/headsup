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

.PHONY: setup data index eval eval-fresh verify live ui
setup: data
	"$(PYTHON)" -m venv .venv
	"$(PY)" -m pip install -e "vendor/selfgraph[code,mcp]" rank_bm25 fastembed numpy tiktoken pyarrow asgiref sqlparse

data verify:
	"$(PYTHON)" -B scripts/fetch_data.py $@

# eval-fresh takes hours and uses the Codex CLI with a ChatGPT login.
index eval eval-fresh live ui:
	"$(PY)" -B scripts/fetch_data.py $@
