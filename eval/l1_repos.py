"""Repositories for the Layer 1 replications (eval/PREREG_L1_PYTEST.md, eval/PREREG_L1_MULTI.md).

Each entry fixes, before any data is fetched: what counts as non-test source code (for labels and diff parsing),
how file paths and dotted modules map to indexed files (for the graph arm), and what the code index skips.
"""
from __future__ import annotations

REPOS = {
    "pytest": {
        "repo": "pytest-dev/pytest", "branch": "main", "list_limit": 1200,
        "code_prefixes": ("src/_pytest/", "src/pytest/"), "exclude": ("/tests/",),
        "path_prefixes": ("src/",), "module_roots": ("", "src/"),
        "ignore": ["testing/", "doc/", "bench/", "scripts/", "extra/", "changelog/", ".github/"],
        "commit_patches": True,
    },
    "sentry": {  # a company's production monorepo (FSL-licensed: diffs are not committed, only PR numbers + hashes)
        "repo": "getsentry/sentry", "branch": "master", "list_limit": 600,
        "code_prefixes": ("src/sentry/",), "exclude": ("/tests/", "/testutils/", "/migrations/", "src/sentry/static/"),
        "path_prefixes": ("src/",), "module_roots": ("", "src/"),
        "ignore": ["tests/", "static/", "fixtures/", "bin/", "config/", "devenv/", "self-hosted/", "api-docs/",
                   "src/sentry/static/", "src/sentry/testutils/", "src/sentry/migrations/", "src/sentry/templates/",
                   "src/sentry/locale/", "src/apigw/", "src/bitfield/", "src/social_auth/", "src/sudo/", "migrations/"],
        "commit_patches": False,
    },
    "pydantic": {
        "repo": "pydantic/pydantic", "branch": "main", "list_limit": 1200,
        "code_prefixes": ("pydantic/",), "exclude": ("/tests/",),
        "path_prefixes": ("pydantic/",), "module_roots": ("",),
        "ignore": ["tests/", "docs/", "release/", "scripts/", ".github/"],
        "commit_patches": True,
    },
    "black": {
        "repo": "psf/black", "branch": "main", "list_limit": 1200,
        "code_prefixes": ("src/black/", "src/blib2to3/", "src/blackd/"), "exclude": ("/tests/",),
        "path_prefixes": ("src/",), "module_roots": ("", "src/"),
        "ignore": ["tests/", "docs/", "scripts/", "gallery/", "action/", "profiling/", ".github/"],
        "commit_patches": True,
    },
}
N_PRS = 250


def is_source(cfg: dict, path: str) -> bool:
    return (path.startswith(cfg["code_prefixes"]) and path.endswith(".py")
            and not any(x in path for x in cfg["exclude"]))
