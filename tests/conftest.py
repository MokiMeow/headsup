"""Load the real retrieval and scoring modules without SDKs or tokenizer downloads."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest


@pytest.fixture(scope="session")
def offline():
    # The runners import their siblings as top-level modules. Only run_layer4's
    # report needs the Layer 1 bootstrap and its numerical dependencies.
    stubs = {
        "selfgraph": SimpleNamespace(SelfGraph=object),
        "run_layer1": SimpleNamespace(paired_bootstrap=None),
        "tiktoken": SimpleNamespace(get_encoding=lambda name: ByteEncoder()),
    }
    with patch.dict(sys.modules, stubs), pytest.MonkeyPatch.context() as env:
        env.setenv("SELFGRAPH_USAGE_REPORT", "off")
        env.setattr(sys, "path", sys.path.copy())
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
        import cceval_ctx
        import run_cceval
        import run_layer4
        from headsup import brief, changes, codegraph

    return SimpleNamespace(ctx=cceval_ctx, scoring=run_cceval, layer4=run_layer4,
                           briefing=brief, changes=changes, graph=codegraph)


class ByteEncoder:
    """One token per UTF-8 byte for reproducible packing boundaries."""

    def encode(self, text, *, disallowed_special):
        return text.encode("utf-8")
