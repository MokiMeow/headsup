"""Build ui/diagrams.html: every diagram inline, with a short caption and its sources.

Run after scripts/make_diagrams.py. The page reads nothing at runtime.
"""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
D = ROOT / "docs" / "diagrams"
F = json.loads((ROOT / "ui/data/facts.json").read_text(encoding="utf-8"))
L6, T = F["l6"], F["l6"]["tests"]["headsup vs vector"]


def p1(x):
    return f"{x * 100 + 1e-6:.1f}"


SECTIONS = [
    ("architecture", "How it works",
     "SelfGraph parses the repository and its pull requests into entities and relations, and HydraDB stores them as one graph. "
     "HeadsUp reads that graph for two jobs: the cross-file definitions an agent needs (agent context), and the recent changes "
     "that reach a task (pre-flight briefing). Agents reach it through the MCP server, the CLI, a Claude Code hook or the web UI."),
    ("task-2793", "One task, two retrievals",
     "CrossCodeEval task 2793 ends at <code>return Job.</code>. The benchmark's vector retrieval returned a lookalike client from a "
     "different package, and the model guessed <code>from_dict</code>, which this class does not have. HeadsUp followed the import "
     "to <code>sbi_web_api_py/job.py</code> and listed the real members, so the model wrote <code>from_json(res)</code>, the gold answer."),
    ("benchmark", "The headline result",
     f"On 400 official test tasks, HeadsUp (graph plus vector) gets {p1(L6['arms']['headsup']['em'])}% exact match against "
     f"{p1(L6['arms']['vector']['em'])}% for the official vector RAG: +{p1(T['em_diff'])} points, 95% CI +{p1(T['em_ci'][0])} to "
     f"+{p1(T['em_ci'][1])}, {T['wins']} wins and {T['losses']} losses, McNemar p = 1.2 &times; 10<sup>&minus;6</sup>. The gain holds with "
     "comments stripped, on repositories never seen during design, and on a second model family (gpt-6.3-astra: +9.3 points, 52 wins and 15 losses)."),
    ("merge-pilot", "The problem it was built for",
     "Twelve staged collisions: one team renames a helper while another team's agent edits code that calls it. Every patch passes "
     "alone. Without a briefing all twelve break after merge; with one, a single break remains. On this small pilot the vector "
     "briefing and the graph briefing tie, which is why the headline comparison is CrossCodeEval."),
    ("collision-radar", "Collision radar on a live repository",
     f"On SelfGraph's own {F['live']['open_prs']} open pull requests, the radar found {F['live']['pairs']} interacting pairs, "
     f"{F['live']['hidden']} of them linked only through a call with no file in common. A file-overlap check cannot see those. "
     f"We reviewed all {F['live']['hidden']} by hand and published the review."),
    ("speed-cost", "Speed and cost",
     f"A briefing takes {F['speed']['brief_after_ms']:.0f} ms ({F['speed']['brief_speedup']:.0f}x faster than the first version, "
     f"with identical output on all {F['speed']['tasks']} tasks), so it can run on every prompt. On CrossCodeEval the accuracy gain "
     "comes at the same input-token budget, with shorter answers and slightly lower latency."),
    ("eval-protocol", "How the numbers were made",
     "The design was frozen on 100 dev tasks before the 400 test tasks ran. Every arm used the same model, prompt and token cap. "
     "Statistics are paired. <code>make eval</code> replays every number from the saved runs without API keys, and the site's "
     "numbers are checked by unit tests."),
]

CHIPS = [
    (f"+{p1(T['em_diff'])} pts", "exact match over official vector RAG"),
    (f"{T['wins']} / {T['losses']}", "tasks won / lost against it"),
    ("2 models", "+9.5 and +9.3 on two model families"),
    ("same tokens", f"{L6['arms']['headsup']['median_input_tokens']:,.0f} vs {L6['arms']['vector']['median_input_tokens']:,.0f} median"),
    (f"{F['speed']['brief_after_ms']:.0f} ms", "per pre-flight briefing"),
    ("50 / 50", "HydraDB contexts identical to SQLite"),
]


def svg_inline(name):
    s = (D / f"{name}.svg").read_text(encoding="utf-8")
    s = re.sub(r' width="1200" height="675"', ' role="img"', s, count=1)
    # marker ids must stay unique once several SVGs share one page
    return s.replace('id="mg"', f'id="mg-{name}"').replace('id="ma"', f'id="ma-{name}"') \
            .replace("url(#mg)", f"url(#mg-{name})").replace("url(#ma)", f"url(#ma-{name})")


figs = ""
toc = ""
for i, (name, title, cap) in enumerate(SECTIONS, 1):
    toc += f'<a href="#{name}"><span>{i:02d}</span>{title}</a>'
    figs += (f'<section id="{name}"><div class="num">{i:02d}</div><h2>{title}</h2>'
             f'<figure>{svg_inline(name)}</figure><p>{cap}</p>'
             f'<p class="dl"><a href="/img/diagrams/{name}.png" download>PNG</a> · '
             f'<a href="https://github.com/MokiMeow/headsup/blob/main/docs/diagrams/{name}.svg">SVG source</a></p></section>')
chips = "".join(f'<div class="chip"><b>{a}</b><span>{b}</span></div>' for a, b in CHIPS)

HTML = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>HeadsUp in seven diagrams</title><meta name="description" content="How HeadsUp works and what it measured, in seven diagrams: architecture, task 2793, the CrossCodeEval result, the merge pilot, the collision radar, speed and cost, and the evaluation protocol.">
<meta property="og:title" content="HeadsUp in seven diagrams"><meta property="og:image" content="https://headsup-graph.vercel.app/img/diagrams/benchmark.png"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="https://headsup-graph.vercel.app/img/diagrams/benchmark.png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600;700&family=Geist+Mono:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root{{--bg:#ebe6dc;--paper:#fbfaf7;--ink:#1d1c1a;--mute:#5f5b55;--line:#e0dacf;--acc:#ff4d2e;--acct:#c2321b}}
*{{box-sizing:border-box}} html{{scroll-behavior:smooth}} body{{margin:0;background:var(--bg);color:var(--ink);font:17px/1.65 Geist,system-ui,sans-serif;-webkit-font-smoothing:antialiased}}
header{{max-width:1120px;margin:0 auto;padding:24px 24px 0;display:flex;gap:14px;align-items:center;font-size:15px}}
header a{{color:var(--ink);text-decoration:none}} header .sp{{flex:1}} header .btn{{border:1px solid var(--line);background:var(--paper);padding:6px 12px;border-radius:999px;white-space:nowrap}}
.brand{{display:flex;gap:8px;align-items:center;font-weight:650}} .brand i{{width:9px;height:9px;border-radius:50%;background:var(--acc)}}
.hero{{max-width:1120px;margin:40px auto 0;padding:0 24px}} h1{{font-size:44px;line-height:1.1;letter-spacing:-.025em;margin:0 0 12px;text-wrap:balance}}
.lede{{color:var(--mute);font-size:19px;max-width:760px;margin:0 0 28px}}
.chips{{display:grid;grid-template-columns:repeat(6,1fr);gap:10px}} .chip{{background:var(--paper);border:1px solid var(--line);border-radius:12px;padding:14px 14px 12px}}
.chip b{{display:block;font:650 20px/1.2 "Geist Mono",monospace;color:var(--acct);letter-spacing:-.02em}} .chip span{{display:block;font-size:13px;color:var(--mute);line-height:1.35;margin-top:4px}}
nav.toc{{max-width:1120px;margin:22px auto 0;padding:0 24px;display:flex;flex-wrap:wrap;gap:8px}}
nav.toc a{{color:var(--ink);text-decoration:none;font-size:14px;background:var(--paper);border:1px solid var(--line);border-radius:999px;padding:6px 12px 6px 8px;display:flex;gap:8px;align-items:center}}
nav.toc a span{{font:600 11px "Geist Mono",monospace;color:var(--acct);background:#ffe5de;border-radius:999px;padding:2px 6px}} nav.toc a:hover{{border-color:var(--acc)}}
main{{max-width:1120px;margin:24px auto 80px;padding:0 24px}}
section{{background:var(--paper);border:1px solid var(--line);border-radius:18px;padding:30px 32px 22px;margin:0 0 22px;scroll-margin-top:16px}}
.num{{font:600 12px "Geist Mono",monospace;color:var(--acct);letter-spacing:.08em}} h2{{font-size:26px;letter-spacing:-.015em;margin:2px 0 16px}}
figure{{margin:0 0 18px}} figure svg{{width:100%;height:auto;display:block;border-radius:12px;border:1px solid var(--line)}}
p{{margin:0 0 12px;max-width:860px}} code{{font:14.5px "Geist Mono",monospace;background:#f1ede5;border:1px solid var(--line);border-radius:5px;padding:1px 5px}}
a{{color:var(--acct);text-underline-offset:3px}} .dl{{font-size:14px;color:var(--mute)}}
footer{{max-width:1120px;margin:0 auto 60px;padding:0 24px;color:var(--mute);font-size:14px}}
@media(max-width:900px){{.chips{{grid-template-columns:repeat(3,1fr)}} h1{{font-size:34px}}}}
@media(max-width:560px){{header{{gap:8px;font-size:13.5px}} header .btn{{padding:5px 10px}} .chips{{grid-template-columns:repeat(2,1fr)}} section{{padding:20px 14px 14px;border-radius:12px}} h2{{font-size:21px}} figure svg{{border-radius:8px}}}}
</style></head><body>
<header><a class="brand" href="/"><i></i>HeadsUp</a><span class="sp"></span><a class="btn" href="/">Live demo</a><a class="btn" href="/article">Article</a><a class="btn" href="https://github.com/MokiMeow/headsup">GitHub</a></header>
<div class="hero"><h1>HeadsUp in seven diagrams</h1>
<p class="lede">A SelfGraph code graph on HydraDB that tells AI coding agents what other teams changed before they edit, and hands them the right code from other files. Every number below is generated from the saved results that <code>make eval</code> replays.</p>
<div class="chips">{chips}</div></div>
<nav class="toc">{toc}</nav>
<main>{figs}</main>
<footer>Diagrams are generated by <a href="https://github.com/MokiMeow/headsup/blob/main/scripts/make_diagrams.py">scripts/make_diagrams.py</a> from <code>ui/data/facts.json</code> and <code>ui/data/cceval.json</code>. Built for the HydraDB Prove It hackathon.</footer>
</body></html>
"""

if __name__ == "__main__":
    (ROOT / "ui" / "diagrams.html").write_text(HTML, encoding="utf-8", newline="\n")
    print("wrote ui/diagrams.html", len(HTML))
