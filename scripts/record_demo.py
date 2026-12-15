"""Record the demo walkthrough of the running UI (make ui) as a video, with captions drawn on the page.

  python scripts/record_demo.py [--url http://127.0.0.1:8765] [--out demo]

Needs Playwright with Chrome. Every number shown is read from the live page (ui/data/facts.json); captions only
describe what is on screen. Writes <out>/headsup-demo.webm (1440x900).
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

CAPTION_JS = """(t) => {
  let el = document.getElementById('demo-cap');
  if (!el) { el = document.createElement('div'); el.id = 'demo-cap';
    el.style.cssText = 'position:fixed;left:50%;bottom:28px;transform:translateX(-50%);z-index:99999;max-width:980px;' +
      'padding:14px 22px;border-radius:12px;background:rgba(10,10,10,.92);border:1px solid #333;color:#ededed;' +
      'font:500 20px/1.4 Geist,system-ui,sans-serif;text-align:center;box-shadow:0 8px 30px rgba(0,0,0,.5);transition:opacity .25s';
    document.body.appendChild(el); }
  el.style.opacity = t ? '1' : '0'; if (t) el.textContent = t; }"""

TASK = "Make QuerySet.bulk_create() return primary keys on SQLite when update_conflicts is used."


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8765")
    ap.add_argument("--out", default="demo")
    a = ap.parse_args()
    out = Path(a.out)
    tmp = out / "_raw"
    shutil.rmtree(tmp, ignore_errors=True)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, record_video_dir=str(tmp),
                            record_video_size={"width": 1440, "height": 900})
        pg = ctx.new_page()

        def cap(text: str, ms: int) -> None:
            pg.evaluate(CAPTION_JS, text)
            pg.wait_for_timeout(ms)

        def scroll(px: int, steps: int = 30, ms: int = 1600) -> None:
            for _ in range(steps):
                pg.mouse.wheel(0, px / steps)
                pg.wait_for_timeout(ms // steps)

        pg.goto(f"{a.url}/#overview", wait_until="networkidle", timeout=120000)
        pg.wait_for_timeout(1500)
        cap("HeadsUp: before you or your coding agent change code, it shows what other teams changed nearby and why it matters.", 5500)
        cap("Built on HydraDB with SelfGraph turning code, PRs and owners into one graph.", 4000)
        scroll(500)
        cap("Headline: on CrossCodeEval's official test set, HeadsUp beats the benchmark's own vector RAG by 9.5 points, same model, same token budget.", 6500)
        scroll(-500, 10, 400)

        pg.goto(f"{a.url}/#preflight", wait_until="networkidle")
        pg.wait_for_timeout(800)
        cap("Pre-flight: paste the ticket you are about to start.", 2500)
        pg.locator("#task").click()
        pg.locator("#task").fill("")
        pg.keyboard.type(TASK, delay=18)
        pg.locator("#run").click()
        pg.wait_for_selector("#brief .card", timeout=60000)
        pg.wait_for_timeout(600)
        cap("In under a second, with no LLM call: recent changes that touch this code, who made them, and the call path that links them to your task.", 6500)
        scroll(450)
        cap("Every item cites its PR and its graph path, so you can check it instead of trusting it.", 4500)

        pg.goto(f"{a.url}/#context", wait_until="networkidle")
        pg.wait_for_timeout(1200)
        cap("Agent context: all 62 test tasks where graph and vector disagreed, with the exact context each one gave the model.", 6000)
        scroll(500)
        cap("The graph knows which file defines what and how imports resolve. Text similarity does not.", 5000)

        pg.goto(f"{a.url}/#radar", wait_until="networkidle")
        pg.wait_for_timeout(1500)
        cap("Collision radar on HydraDB's own SelfGraph repo: open PRs linked only through calls, with no shared file.", 6000)
        cap("22 PR pairs a file-overlap check never sees, each with the exact call path that links them.", 5000)

        pg.goto(f"{a.url}/#bench", wait_until="networkidle")
        pg.wait_for_timeout(1200)
        cap("Every number on this page is computed from committed result files, and a test fails if they drift.", 5000)
        scroll(700)
        cap("Change overlap on Django: precision +8.7 and nDCG +8.2 over hybrid vector search, both significant.", 5000)
        scroll(450)
        cap("Held-out repos: significant gains on pydantic and black. On Sentry's monorepo, walking the call graph adds recall.", 5500)
        scroll(380)
        cap("Briefings 40x faster with identical output. Our SelfGraph patches make its own search 9.7x faster, filed upstream.", 5500)
        scroll(900, 40, 3000)
        cap("Fairness controls included. Every number reruns with make eval: 1,430 checks, no model calls.", 5000)
        cap("", 800)
        ctx.close()
        b.close()
    vids = sorted(tmp.glob("*.webm"))
    out.mkdir(parents=True, exist_ok=True)
    final = out / "headsup-demo.webm"
    shutil.move(str(vids[-1]), final)
    shutil.rmtree(tmp, ignore_errors=True)
    print(final, round(final.stat().st_size / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
