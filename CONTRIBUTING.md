# Contributing

## Offline checks

Use Python 3.12 from the repo root. Install pytest once in your virtual environment
with `python -m pip install pytest`. The checks themselves need no network or database.

```sh
python -B -m pytest -q -p no:cacheprovider tests
python -m compileall -q headsup eval scripts tests
```

The unit suite uses a byte counter to exercise packing without downloading tokenizer
data. Two strict expected failures track budgets smaller than the context heading.
Run the separate saved-artifact checks with `python -B -m pytest scripts/test_replay.py`.

## Replay saved evaluations

Use a full Git checkout. Run `make setup`, `make eval`, then `make verify`.
On Windows run `.\eval.ps1 -Target setup`, then repeat with `eval` and `verify`.
Setup downloads inputs. Replay can fetch missing Git objects and uses saved answers.
Verification runs offline. See [reproduction instructions](docs/reproduce.md) for
coverage rules and output locations.

## Preregister changes

Commit the relevant `eval/PREREG*.md` protocol before running a new test comparison.
Freeze the split, arms, budget, metrics and failure policy. Tune on dev only.
Record amendments before using them. The protocol commit must be a strict ancestor
of the first result commit. Keep saved logs intact.
