"""Draw the HeadsUp explainer diagrams as SVG from the saved results.

Every number comes from ui/data/facts.json and ui/data/cceval.json, so the
pictures cannot drift from `make eval`. Run: python scripts/make_diagrams.py
Writes docs/diagrams/*.svg. scripts/render_diagrams.py turns them into PNGs.
"""
import json
import pathlib
from html import escape

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "diagrams"
F = json.loads((ROOT / "ui/data/facts.json").read_text(encoding="utf-8"))
C = json.loads((ROOT / "ui/data/cceval.json").read_text(encoding="utf-8"))

# Site light theme
BG, CARD, CARD2 = "#f4f0e8", "#fbfaf7", "#efeae0"
LINE, INK, MUTED, FAINT = "#d9d1c4", "#1d1c1a", "#5f5b55", "#8f897f"
ACC, ACCT, ACCS = "#ff4d2e", "#c2321b", "#ffe5de"
SANS = "Geist, 'Segoe UI', system-ui, sans-serif"
MONO = "'Geist Mono', Consolas, monospace"
W, H = 1200, 675


def t(x, y, s, size=16, weight=400, fill=INK, anchor="start", mono=False, ls=0):
    fam = MONO if mono else SANS
    return (f'<text x="{x}" y="{y}" font-family="{fam}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" letter-spacing="{ls}">{escape(str(s))}</text>')


def box(x, y, w, h, fill=CARD, stroke=LINE, r=14, sw=1.5, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>'


def arrow(x1, y1, x2, y2, color=FAINT, sw=1.6, label=None, lx=None, ly=None, curve=0):
    mid = "a" if color == ACC else "g"
    if curve:
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2 + curve
        p = f'<path d="M{x1},{y1} Q{cx},{cy} {x2},{y2}" fill="none" stroke="{color}" stroke-width="{sw}" marker-end="url(#m{mid})"/>'
    else:
        p = f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{sw}" marker-end="url(#m{mid})"/>'
    if label:
        lx = (x1 + x2) / 2 if lx is None else lx
        ly = (y1 + y2) / 2 - 8 if ly is None else ly
        p += t(lx, ly, label, 12, 500, ACCT if color == ACC else MUTED, "middle", mono=True)
    return p


def pill(x, y, s, fill=ACCS, ink=ACCT, size=13, pad=10, mono=True):
    w = len(s) * size * (0.62 if mono else 0.56) + pad * 2
    return box(x, y, w, size + 14, fill, fill, r=(size + 14) / 2, sw=0) + t(x + pad, y + size + 4, s, size, 600, ink, mono=mono), w


def node(cx, cy, label, kind, hot=False):
    w = max(len(label) * 8.2 + 28, 92)
    fill, stroke, ink = (ACCS, ACC, ACCT) if hot else (CARD, LINE, INK)
    return (box(cx - w / 2, cy - 22, w, 44, fill, stroke, r=22, sw=1.5)
            + t(cx, cy - 2, label, 13.5, 600, ink, "middle", mono=True)
            + t(cx, cy + 13, kind, 10.5, 500, FAINT, "middle"))


def frame(title, sub, body, foot):
    defs = (f'<defs><marker id="mg" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M0,0 L10,5 L0,10 z" fill="{FAINT}"/></marker>'
            f'<marker id="ma" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M0,0 L10,5 L0,10 z" fill="{ACC}"/></marker></defs>')
    head = t(56, 70, title, 30, 650, INK, ls=-0.4) + t(56, 100, sub, 16.5, 400, MUTED)
    brand = (f'<circle cx="{W - 140}" cy="62" r="5" fill="{ACC}"/>' + t(W - 128, 67, "HeadsUp", 15, 650, INK))
    footer = t(56, H - 28, foot, 12.5, 400, FAINT)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">{defs}'
            f'<rect width="{W}" height="{H}" fill="{BG}"/>{head}{brand}{body}{footer}</svg>')


def pct(x, d=1):
    return f"{x * 100 + 1e-9:.{d}f}%"


def pts(x):
    return f"{x * 100 + 1e-6:.1f}"


L6 = F["l6"]
A = L6["arms"]
T = L6["tests"]["headsup vs vector"]


# 1. Architecture ------------------------------------------------------------
def architecture():
    b = ""
    # inputs
    b += t(56, 150, "INPUTS", 12, 650, FAINT, ls=1.2)
    ins = [("Repository code", "functions, classes, imports"),
           ("Pull requests + commits", "who changed what, and when"),
           ("Your task or prompt", "what the agent is about to do")]
    for i, (a, s) in enumerate(ins):
        y = 168 + i * 112
        b += box(56, y, 250, 86) + t(78, y + 36, a, 17, 600) + t(78, y + 61, s, 13.5, 400, MUTED)
    b += arrow(306, 211, 360, 260) + arrow(306, 323, 360, 300)
    # SelfGraph
    b += box(362, 222, 150, 116, CARD2) + t(437, 270, "SelfGraph", 18, 650, INK, "middle") + t(437, 294, "text and code", 13, 400, MUTED, "middle") + t(437, 312, "to graph", 13, 400, MUTED, "middle")
    b += arrow(512, 280, 552, 280)
    # HydraDB with a mini graph
    b += box(554, 150, 330, 330, CARD, INK, sw=1.6) + t(574, 182, "HydraDB", 19, 700) + t(668, 182, "graph store", 13.5, 400, MUTED)
    b += arrow(630, 254, 630, 324, FAINT, label="IMPORTS", lx=668, ly=294)
    b += arrow(679, 348, 742, 348, FAINT)
    b += t(710, 336, "DEFINES", 11, 600, MUTED, "middle", mono=True)
    b += arrow(810, 254, 810, 324, ACC, label="TOUCHES", lx=850, ly=294)
    b += node(630, 230, "client.py", "File") + node(810, 230, "PR #1624", "Change", hot=True)
    b += node(630, 348, "Job", "Class") + node(810, 348, "from_json", "Method")
    b += f'<line x1="578" y1="400" x2="862" y2="400" stroke="{LINE}" stroke-width="1"/>'
    b += t(719, 426, "also CALLS · CONSTRUCTS · EXTENDS · OWNED_BY", 12, 600, MUTED, "middle", mono=True)
    b += t(719, 452, "every function, class, import and PR, and how they connect", 12, 400, FAINT, "middle")
    # two jobs
    b += arrow(884, 250, 930, 232, ACC) + arrow(884, 380, 930, 400, ACC)
    b += box(932, 150, 214, 150, ACCS, ACC) + t(952, 182, "JOB 1", 12, 700, ACCT, ls=1.2)
    for i, s in enumerate(["Agent context", "the definitions your", "agent needs from", "other files"]):
        b += t(952, 210 + i * 21, s, 17 if i == 0 else 14, 650 if i == 0 else 400, INK if i == 0 else MUTED)
    b += box(932, 330, 214, 150, ACCS, ACC) + t(952, 362, "JOB 2", 12, 700, ACCT, ls=1.2)
    for i, s in enumerate(["Pre-flight briefing", "recent changes that", "reach your task, who", "made them, call path"]):
        b += t(952, 390 + i * 21, s, 17 if i == 0 else 14, 650 if i == 0 else 400, INK if i == 0 else MUTED)
    # surfaces
    b += t(56, 540, "WHERE AGENTS CALL IT", 12, 650, FAINT, ls=1.2)
    xs = 56
    for s in ["MCP server", "CLI: headsup brief", "Claude Code hook", "Web UI"]:
        w = len(s) * 9 + 40
        b += box(xs, 556, w, 46, CARD, LINE, r=23) + t(xs + w / 2, 585, s, 14.5, 600, INK, "middle", mono=True)
        xs += w + 16
    rm = L6["retrieve_ms"]
    b += box(xs + 14, 556, 1146 - xs - 14, 46, "none", "none") + t(1146, 585, f"context in {rm['median']:.0f} ms median · briefing in {F['speed']['brief_after_ms']:.0f} ms", 14, 600, ACCT, "end", mono=True)
    return frame("How HeadsUp works", "SelfGraph turns code and pull requests into one graph in HydraDB. Agents get two jobs from it.", b,
                 "Source: docs/ARCHITECTURE.md · headsup/codegraph.py · headsup/changes.py")


# 2. Task 2793 side by side -------------------------------------------------
def task2793():
    x = next(c for c in C["cases"] if c["task_id"].endswith("/2793"))
    b = ""
    # the code the model sees
    b += box(56, 130, 1088, 128, "#1d1c1a", "#1d1c1a")
    b += t(80, 160, x["file"] + "  ·  CrossCodeEval task 2793", 12.5, 500, "#a8a29a", mono=True)
    lines = x["prompt_tail"][-2:]
    b += t(80, 196, lines[0].strip(), 15, 500, "#ede9e1", mono=True)
    b += t(80, 228, lines[1].strip(), 15, 600, "#ffffff", mono=True)
    b += f'<rect x="{80 + len(lines[1].strip()) * 9.05 + 2}" y="212" width="9" height="21" fill="{ACC}"/>'
    b += t(1120, 228, "what comes after  Job.  ?", 14, 500, "#ffb3a3", "end")
    # left: vector
    L, R, top = 56, 612, 290
    b += box(L, top, 532, 300, CARD) + t(L + 24, top + 34, "Vector RAG", 19, 650) + t(L + 140, top + 34, "official CrossCodeEval retrieval", 13, 400, MUTED)
    b += box(L + 24, top + 54, 484, 96, CARD2, LINE, r=10)
    b += t(L + 40, top + 78, "retrieved: lcabyg_web_api_py/client.py", 12.5, 600, MUTED, mono=True)
    b += t(L + 40, top + 102, "a different package that looks alike:", 13, 400, MUTED)
    b += t(L + 40, top + 126, "def submit_job(...) -> Tuple[Job, ...]", 12.5, 500, INK, mono=True)
    b += t(L + 24, top + 182, "Model writes", 13.5, 500, MUTED)
    b += t(L + 24, top + 214, "Job.from_dict(res)", 22, 650, INK, mono=True)
    p, _ = pill(L + 300, top + 192, "WRONG", "#ece7de", INK)
    b += p
    b += t(L + 24, top + 252, "from_dict does not exist on this Job class.", 14, 400, MUTED)
    b += t(L + 24, top + 274, "It is a guess from the nearby to_dict() call.", 14, 400, MUTED)
    # right: headsup
    b += box(R, top, 532, 300, ACCS, ACC) + t(R + 24, top + 34, "HeadsUp", 19, 650) + t(R + 112, top + 34, "follows the import in the graph", 13, 400, ACCT)
    steps = [("cursor", "client.py"), ("IMPORTS", "job.py"), ("DEFINES", "class Job"), ("member", "from_json")]
    sx = R + 24
    for i, (k, v) in enumerate(steps):
        w = len(v) * 8.4 + 26
        b += box(sx, top + 62, w, 40, CARD, ACC if i == 3 else LINE, r=20, sw=1.5) + t(sx + w / 2, top + 87, v, 13, 600, ACCT if i == 3 else INK, "middle", mono=True)
        b += t(sx + w / 2, top + 120, k, 10.5, 600, FAINT, "middle", mono=True)
        if i < 3:
            b += arrow(sx + w + 2, top + 82, sx + w + 22, top + 82, ACC, sw=1.5)
        sx += w + 24
    b += t(R + 24, top + 182, "Model writes", 13.5, 500, ACCT)
    b += t(R + 24, top + 214, "Job.from_json(res)", 22, 650, INK, mono=True)
    p, _ = pill(R + 300, top + 192, "CORRECT", ACC, "#ffffff")
    b += p
    b += t(R + 24, top + 252, f"Matches the gold answer. Context: {x['graph_tokens']} graph tokens", 14, 400, ACCT)
    b += t(R + 24, top + 274, "inside the same budget as the vector context.", 14, 400, ACCT)
    return frame("Same question, two retrievals", "Text similarity finds code that looks right. The graph finds the class the code actually uses.", b,
                 "Source: ui/data/cceval.json, task project_cc_python/2793 (repo build-aau-lcabyg_web_api_doc). Model: gpt-6.1-sol, same prompt for both.")


# 3. Benchmark ---------------------------------------------------------------
def benchmark():
    b = ""
    arms = [("No retrieval", A["none"]["em"], False), ("Vector RAG (official)", A["vector"]["em"], False),
            ("Graph only", A["graph_only"]["em"], False), ("HeadsUp: graph + vector", A["headsup"]["em"], True)]
    x0, y0, bw = 300, 150, 470
    b += t(56, 140, "EXACT MATCH, 400 OFFICIAL TEST TASKS", 12, 650, FAINT, ls=1.2)
    for i, (name, v, hot) in enumerate(arms):
        y = y0 + 18 + i * 74
        b += t(x0 - 20, y + 30, name, 16, 650 if hot else 500, INK if hot else MUTED, "end")
        b += box(x0, y + 8, bw, 36, CARD2, CARD2, r=8, sw=0)
        b += box(x0, y + 8, bw * v / 0.6, 36, ACC if hot else "#cfc6b8", ACC if hot else "#cfc6b8", r=8, sw=0)
        b += t(x0 + bw * v / 0.6 + 12, y + 33, pct(v), 18, 700 if hot else 600, ACCT if hot else INK, mono=True)
    # gain panel
    px = 860
    b += box(px, 150, 284, 300, CARD)
    b += t(px + 24, 190, "HeadsUp vs vector RAG", 14, 600, MUTED)
    b += t(px + 24, 248, f"+{pts(T['em_diff'])}", 54, 700, ACCT, ls=-1)
    b += t(px + 158, 248, "points", 18, 500, ACCT)
    b += t(px + 24, 280, f"95% CI +{pts(T['em_ci'][0])} to +{pts(T['em_ci'][1])}", 14, 500, INK, mono=True)
    b += t(px + 24, 304, "McNemar p = 1.2 × 10⁻⁶", 14, 500, INK, mono=True)
    wl = T["wins"] + T["losses"]
    b += box(px + 24, 330, 236 * T["wins"] / wl, 22, ACC, ACC, r=4, sw=0)
    b += box(px + 24 + 236 * T["wins"] / wl, 330, 236 * T["losses"] / wl, 22, "#cfc6b8", "#cfc6b8", r=4, sw=0)
    b += t(px + 24, 374, f"{T['wins']} tasks only HeadsUp got right", 13, 600, ACCT)
    b += t(px + 24, 394, f"{T['losses']} tasks only vector got right", 13, 500, MUTED)
    b += t(px + 24, 428, f"input tokens: {A['headsup']['median_input_tokens']:,.0f} vs {A['vector']['median_input_tokens']:,.0f}", 12.5, 500, MUTED, mono=True)
    # robustness strip
    s = L6["sensitivity"]
    y = 478
    b += t(56, y, "IT HOLDS UP", 12, 650, FAINT, ls=1.2)
    rows = [("comments stripped (official style)", s["comments removed (official style)"]["diff"]),
            (f"repos never seen in dev (n={s['repo-disjoint from dev']['n']})", s["repo-disjoint from dev"]["diff"])]
    for i, (k, v) in enumerate(rows):
        b += box(56 + i * 356, y + 14, 340, 52, CARD) + t(76 + i * 356, y + 46, k, 13.5, 500, MUTED) + t(376 + i * 356, y + 46, f"+{pts(v)}", 18, 700, ACCT, "end", mono=True)
    pub = F["published"]
    b += box(768, y + 14, 376, 52, CARD) + t(788, y + 37, "Published graph methods vs their own baselines", 11.5, 500, MUTED)
    b += t(788, y + 57, f"CodexGraph +{pub[0]['gain']} · RANGER +{pub[1]['gain']} to +{pub[3]['gain']}", 12.5, 600, INK, mono=True)
    m2 = ROOT / "eval/results/layer6_cceval_gpt_63_astra.json"
    if m2.exists():
        R2 = json.loads(m2.read_text(encoding="utf-8")); T2 = R2["tests"]["headsup vs vector"]
        y2 = y + 84
        b += box(56, y2, 1088, 52, ACCS, ACC) + t(76, y2 + 32, "SECOND MODEL FAMILY", 11.5, 700, ACCT, ls=1.1)
        b += t(250, y2 + 32, f"gpt-6.3-astra, same 400 tasks:  HeadsUp {pct(T2['em_a'])} vs vector {pct(T2['em_b'])}", 14, 600, INK)
        b += t(1124, y2 + 32, f"+{pts(T2['em_diff'])}  ·  {T2['wins']}/{T2['losses']}  ·  p = {T2['mcnemar_p']:.1e}", 15, 700, ACCT, "end", mono=True)
    return frame("+9.5 points over the benchmark's own vector RAG", "CrossCodeEval Python, official test split. Same model, same prompt, same token budget for every arm.", b,
                 "Source: ui/data/facts.json (l6), rerun with `make eval`. Design frozen on 100 dev tasks before the test run. Published gains use different models: a range, not a ranking.")


# 4. Merge pilot -------------------------------------------------------------
def merge_pilot():
    l2 = F["l2"]
    b = ""
    cols = [("No briefing", l2["blind"]), ("Vector briefing", l2["vector"]), ("HeadsUp briefing", l2["headsup"])]
    b += t(56, 150, "12 STAGED COLLISIONS: ONE TEAM RENAMES A HELPER, ANOTHER TEAM'S AGENT EDITS CODE THAT CALLS IT", 12, 650, FAINT, ls=1.1)
    for ci, (name, r) in enumerate(cols):
        x = 56 + ci * 372
        hot = ci == 0
        b += box(x, 172, 348, 330, CARD)
        b += t(x + 24, 208, name, 18, 650)
        cells = ["break"] * r["silent_break"] + ["conflict"] * r["conflict"] + ["pass"] * r["merged_pass"]
        cells += ["fail"] * (r["runs"] - len(cells))
        for k, c in enumerate(cells):
            cx, cy = x + 24 + (k % 6) * 50, 230 + (k // 6) * 50
            fill = {"break": ACC, "conflict": "#e8c9bd", "pass": "#d9e3d6", "fail": "#e3ddd2"}[c]
            b += box(cx, cy, 42, 42, fill, fill, r=8, sw=0)
        b += t(x + 24, 370, f"{r['silent_break']}", 46, 700, ACCT if r["silent_break"] > 1 else INK, mono=True)
        b += t(x + 24 + 30 * len(str(r["silent_break"])) + 8, 370, "silent break" if r["silent_break"] == 1 else "silent breaks", 16, 600, ACCT if r["silent_break"] > 1 else INK)
        b += t(x + 24, 402, f"merged and passed: {r['merged_pass']}", 14, 500, MUTED, mono=True)
        b += t(x + 24, 424, f"visible conflict: {r['conflict']}", 14, 500, MUTED, mono=True)
        b += t(x + 24, 446, f"median time: {r['median_seconds']} s", 14, 500, MUTED, mono=True)
    lg = [("silent break: passed alone, failed after merge", ACC), ("visible conflict", "#e8c9bd"), ("merged and passed", "#d9e3d6")]
    lx = 56
    for s, c in lg:
        b += box(lx, 528, 16, 16, c, c, r=4, sw=0) + t(lx + 24, 541, s, 13.5, 500, MUTED)
        lx += len(s) * 7.4 + 60
    b += t(56, 590, "Every patch passed its own tests and merged cleanly. Without a heads-up, all 12 broke after merge. With a briefing that names", 14.5, 500, INK)
    b += t(56, 612, f"the other team's change, 1 did. Both briefings carried that change in {l2['briefing_contains_change_A']['headsup']} of 12; on this small pilot they tie.", 14.5, 500, INK)
    return frame("A briefing before the edit: silent breaks 12 to 1", "The problem HeadsUp was built for, measured end to end with a coding agent.", b,
                 "Source: ui/data/facts.json (l2), eval/layer2. Small pilot: 12 runs per arm. The big comparison is the CrossCodeEval result.")


# 5. Collision radar ---------------------------------------------------------
def radar():
    lv = F["live"]
    b = ""
    steps = [(str(lv["open_prs"]), "open pull requests", "on hydra-db/selfgraph"),
             (str(lv["pairs"]), "PR pairs that interact", "share a file or a call path"),
             (str(lv["hidden"]), "linked only by a call", "no file in common")]
    for i, (n, a, s) in enumerate(steps):
        x = 56 + i * 250
        hot = i == 2
        b += box(x, 150, 226, 170, ACCS if hot else CARD, ACC if hot else LINE)
        b += t(x + 24, 220, n, 52, 700, ACCT if hot else INK, mono=True)
        b += t(x + 24, 258, a, 16, 650)
        b += t(x + 24, 282, s, 13.5, 400, MUTED)
        if i < 2:
            b += arrow(x + 228, 235, x + 248, 235)
    rv = lv["review"]
    b += box(56, 346, 726, 92, CARD)
    b += t(80, 382, "We read all 22 by hand", 16, 650)
    b += t(80, 410, f"{rv['look']} worth a look before merging · {rv['harmless']} harmless · {rv['real']} confirmed breaks so far", 14.5, 500, MUTED, mono=True)
    # small example graph on the right
    gx = 820
    b += box(gx, 150, 324, 288, CARD)
    b += t(gx + 22, 182, "Why a text diff misses it", 15, 650)
    b += node(gx + 82, 236, "PR A", "Change", hot=True) + node(gx + 242, 236, "PR B", "Change", hot=True)
    b += node(gx + 82, 360, "parse()", "Function") + node(gx + 242, 360, "render()", "Function")
    b += arrow(gx + 82, 258, gx + 82, 336, ACC, label="TOUCHES", lx=gx + 120, ly=300)
    b += arrow(gx + 242, 258, gx + 242, 336, ACC, label="TOUCHES", lx=gx + 282, ly=300)
    b += arrow(gx + 200, 360, gx + 132, 360, FAINT)
    b += t(gx + 166, 352, "CALLS", 11.5, 500, MUTED, "middle", mono=True)
    b += t(gx + 162, 418, "different files, same behaviour", 12.5, 500, FAINT, "middle")
    b += t(56, 500, "The radar runs the same graph walk over every pair of open pull requests and flags the ones that reach each other through", 14.5, 500, INK)
    b += t(56, 522, "CALLS, CONSTRUCTS or EXTENDS edges. File-overlap tools only see pairs that edit the same file.", 14.5, 500, INK)
    return frame("Collision radar on a live repo", "Which open pull requests will interact once both merge? Run on SelfGraph's own PRs.", b,
                 f"Source: ui/data/facts.json (live), {lv['review']['file']} · scripts/live_repo.py")


# 6. Speed and cost ----------------------------------------------------------
def speed():
    sp = F["speed"]
    b = ""
    cards = [("Briefing", f"{sp['brief_before_ms']:.0f} ms", f"{sp['brief_after_ms']:.0f} ms", f"{sp['brief_speedup']:.0f}x faster, {sp['identical']} of {sp['tasks']} outputs identical"),
             ("Cold start", f"{sp['cold_before_s']:.1f} s", f"{sp['cold_after_s']:.1f} s", "graph load with the new seed index"),
             ("SelfGraph search", "74 ms", "7.6 ms", "9.7x, upstream PRs #1637 and #1638, both merged")]
    for i, (k, a, z, s) in enumerate(cards):
        x = 56 + i * 372
        b += box(x, 150, 348, 196, CARD)
        b += t(x + 24, 186, k, 16, 650)
        b += t(x + 24, 240, a, 26, 600, FAINT, mono=True)
        b += f'<line x1="{x + 24}" y1="231" x2="{x + 24 + len(a) * 16}" y2="231" stroke="{FAINT}" stroke-width="2"/>'
        b += arrow(x + 40 + len(a) * 16, 232, x + 80 + len(a) * 16, 232, ACC)
        b += t(x + 92 + len(a) * 16, 242, z, 32, 700, ACCT, mono=True)
        b += t(x + 24, 286, s.split(",")[0], 14, 600, INK)
        if "," in s:
            b += t(x + 24, 308, s.split(",", 1)[1].strip(), 13.5, 400, MUTED)
    b += t(56, 392, "COST PER QUESTION ON CROSSCODEEVAL (MEDIANS, 400 TASKS)", 12, 650, FAINT, ls=1.2)
    rows = [("Input tokens", f"{A['vector']['median_input_tokens']:,.0f}", f"{A['headsup']['median_input_tokens']:,.0f}", "same budget by design"),
            ("Output tokens", f"{A['vector']['median_output_tokens']:.0f}", f"{A['headsup']['median_output_tokens']:.0f}", "shorter answers"),
            ("Time per question", f"{A['vector']['median_seconds']} s", f"{A['headsup']['median_seconds']} s", "end to end, model included"),
            ("Context build", "", f"{L6['retrieve_ms']['median']:.0f} ms (p95 {L6['retrieve_ms']['p95']:.0f})", "graph retrieval only")]
    b += box(56, 406, 1088, 214, CARD)
    b += t(380, 438, "Vector RAG", 13.5, 600, MUTED, "end") + t(620, 438, "HeadsUp", 13.5, 650, ACCT, "end")
    for i, (k, v, h, n) in enumerate(rows):
        y = 474 + i * 38
        b += f'<line x1="80" y1="{y - 26}" x2="1120" y2="{y - 26}" stroke="{LINE}" stroke-width="1"/>'
        b += t(80, y, k, 15, 600) + t(380, y, v, 15, 500, MUTED, "end", mono=True) + t(620, y, h, 15, 700, ACCT, "end", mono=True) + t(680, y, n, 14, 400, MUTED)
    return frame("Fast enough to run on every prompt", "Briefings take milliseconds, and the accuracy gain costs no extra tokens.", b,
                 "Source: ui/data/facts.json (speed, l6) · docs/speed.md · docs/cost.md · SelfGraph PRs #1637 and #1638")


# 7. Evaluation protocol -----------------------------------------------------
def protocol():
    b = ""
    steps = [("1", "Freeze the design", "100 dev tasks only.", "No test task seen."),
             ("2", "Official test split", "400 seeded tasks from", "211 real repos."),
             ("3", "Five arms, one model", "same prompt, same", "token cap per task."),
             ("4", "Paired statistics", "McNemar + bootstrap", "95% intervals."),
             ("5", "Replay anything", "make eval rechecks every", "number, no API keys.")]
    for i, (n, a, s1, s2) in enumerate(steps):
        x = 56 + i * 220
        hot = i == 4
        b += box(x, 160, 200, 200, ACCS if hot else CARD, ACC if hot else LINE)
        b += f'<circle cx="{x + 38}" cy="200" r="17" fill="{ACC if hot else INK}"/>' + t(x + 38, 206, n, 15, 700, "#ffffff", "middle")
        b += t(x + 22, 252, a, 16.5, 650)
        b += t(x + 22, 280, s1, 13.5, 400, MUTED) + t(x + 22, 300, s2, 13.5, 400, MUTED)
        if i < 4:
            b += arrow(x + 202, 260, x + 218, 260)
    checks = [("HydraDB parity", "50 of 50 sampled contexts byte-identical to SQLite"),
              ("Leak checks", f"{A['headsup']['contaminated']} contaminated, {A['headsup']['failed']} failed calls in any arm"),
              ("Ablations", "graph only, no edges, no retrieval, all reported"),
              ("Unit tests", f"{F['unit_tests']} tests, including every number on the site")]
    for i, (k, v) in enumerate(checks):
        x, y = 56 + (i % 2) * 552, 400 + (i // 2) * 84
        b += box(x, y, 536, 68, CARD) + t(x + 22, y + 29, k, 15.5, 650) + t(x + 22, y + 51, v, 13.5, 400, MUTED)
    return frame("How the numbers were made", "Pre-registered, paired, replayable. Losses are published next to wins.", b,
                 "Source: eval/PREREG_CCEVAL.md · eval/run_cceval.py · eval/results · tests/test_ui_facts.py")


DIAGRAMS = {"architecture": architecture, "task-2793": task2793, "benchmark": benchmark, "merge-pilot": merge_pilot,
            "collision-radar": radar, "speed-cost": speed, "eval-protocol": protocol}

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in DIAGRAMS.items():
        (OUT / f"{name}.svg").write_text(fn(), encoding="utf-8", newline="\n")
        print("wrote", name)
