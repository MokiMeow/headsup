"""Check that change A (rename) applies on all 12 helpers and leaves Django importable."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_layer2 import DJANGO, WORK, apply_rename, fresh_worktree, instances, oracle_ok  # noqa: E402

CHECK = """
import sys, importlib
sys.path.insert(0, {tree!r})
m = importlib.import_module({module!r})
assert hasattr(m, {new!r}) and not hasattr(m, {old!r}), 'rename not applied'
for mod in ['django.contrib.admin.utils', 'django.template.defaultfilters', 'django.forms',
            'django.core.validators', 'django.utils.html', 'django.utils.http', 'django.utils.text']:
    importlib.import_module(mod)
"""

for inst in instances():
    t = WORK / f"T_{inst['name']}"
    fresh_worktree(t, inst["base"])
    base_ok, _ = oracle_ok(t, inst["module"], inst["oracle"])
    apply_rename(t, inst["module"], inst["name"], inst["new"])
    code = CHECK.format(tree=str(t), module=inst["module"], new=inst["new"], old=inst["name"])
    r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
    status = "ok" if r.returncode == 0 else r.stderr.strip().splitlines()[-1][:160]
    print(f"{inst['name']:20} oracle_on_base={base_ok} rename={status}")
    subprocess.run(["git", "worktree", "remove", "--force", str(t)], cwd=DJANGO, capture_output=True)
