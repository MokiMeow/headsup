"""HeadsUp engine as a Vercel Python function: /api/status, /api/brief, /api/results.

The same server as `python -m headsup.web`, over the saved Django graph, read-only and with no LLM.
The graph ships gzipped (the free plan caps each file at 100 MB) and is unpacked to /tmp once per instance,
which SQLite also needs because it wants a writable directory.
"""
import gzip
import shutil
import sys
from pathlib import Path

LIB = Path(__file__).resolve().parent / "_lib"
sys.path.insert(0, str(LIB))

from headsup.web import Engine, make_handler  # noqa: E402

_DB = Path("/tmp/headsup.sqlite")
if not _DB.exists():  # unpack beside it, then rename, so a crash never leaves a half-written graph
    part = _DB.with_suffix(".part")
    with gzip.open(LIB / "data" / "headsup.sqlite.gz", "rb") as src, open(part, "wb") as dst:
        shutil.copyfileobj(src, dst, 1 << 20)
    part.replace(_DB)

_Handler = make_handler(Engine("sqlite", counts=False, sqlite_path=str(_DB)))


class handler(_Handler):  # Vercel looks for a top-level class named handler
    pass
