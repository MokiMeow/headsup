"""Pick the graph share for Layer 4 on dev only, by the rule frozen in PREREG_LAYER4.md (no LLM involved):
the share with the highest mean rate of gold functions present in the `headsup` context; ties go to 0.5.

  python eval/choose_share.py [--split dev] [--store sqlite]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHARES = (0.33, 0.5, 0.67)


def main(split: str, store: str) -> None:
    rows = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((ROOT / "eval" / "layer4" / f"gold_{split}_{store}").glob("*.json"))]
    elig = [r for r in rows if r["presence"]["vector"]["gold_functions"] > 0]
    print(f"{split}: {len(rows)} instances, {len(elig)} with a gold function")

    def rate(arm: str) -> float:
        return sum(r["presence"][arm]["gold_functions_present"] / r["presence"][arm]["gold_functions"] for r in elig) / len(elig)

    def filerate(arm: str) -> float:
        return sum(r["presence"][arm]["gold_file_in_context"] for r in rows) / len(rows)

    print(f"{'arm':16} {'gold fn present':>16} {'gold file shown':>16}")
    print(f"{'vector':16} {rate('vector'):16.3f} {filerate('vector'):16.3f}")
    scores = {}
    for s in SHARES:
        scores[s] = rate(f"headsup@{s}")
        print(f"{'headsup@' + str(s):16} {scores[s]:16.3f} {filerate(f'headsup@{s}'):16.3f}")
        print(f"{'no_edges@' + str(s):16} {rate(f'no_edges@{s}'):16.3f} {filerate(f'no_edges@{s}'):16.3f}")
    best = max(scores.values())
    pick = 0.5 if scores[0.5] == best else min(s for s in SHARES if scores[s] == best)
    print(f"chosen share: {pick}")
    out = ROOT / "eval" / "layer4" / "share.json"
    out.write_text(json.dumps({"split": split, "n": len(rows), "eligible": len(elig), "scores": scores,
                               "chosen": pick}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev")
    ap.add_argument("--store", default="sqlite")
    a = ap.parse_args()
    main(a.split, a.store)
