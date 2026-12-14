import pytest


def test_first_nonblank_line_keeps_whitespace(offline):
    assert offline.scoring.first_line("\n \t\n  call()  \nignored") == "  call()  "
    assert offline.scoring.first_line(" \n\t") == ""


def test_strip_comment_respects_literals_and_incomplete_code(offline):
    strip = offline.scoring.strip_comment
    assert strip('lookup("#")  # note') == 'lookup("#")'
    assert strip(" call( # unfinished ") == "call( # unfinished"


def test_exact_match_uses_only_first_prediction_line(offline):
    assert offline.scoring.score("\n  call(x)\nignored", "call(x)") == {
        "em": 1, "es": 100, "id_em": 1, "em_nocomment": 1,
    }


def test_score_distinguishes_comment_and_identifier_metrics(offline):
    result = offline.scoring.score("read(x) # note", "read(x)")
    assert result["em_nocomment"] == 1
    assert result["em"] == result["id_em"] == 0
    assert 0 < result["es"] < 100
    assert offline.scoring.score("read(x, 1)", "read(x, 2)")["id_em"] == 1
    assert offline.scoring.score("read(x, y)", "read(y, x)")["id_em"] == 0


def test_paired_bootstrap_is_repeatable(offline):
    boot = offline.scoring.boot
    a, b = [1, 0, 1, 1], [0, 1, 0, 1]
    mean, low, high = boot(a, b, n=500)
    assert (mean, low, high) == boot(a, b, n=500)
    assert low < mean == 0.25 < high
    assert boot(a, a, n=500) == (0, 0, 0)


@pytest.mark.parametrize(("path", "expected"), [
    (" /./.\\django\\db\\query.py  ", "django/db/query.py"),
    ("./src/../DB//Query.py", "src/../DB//Query.py"),
    ("/", ""),
])
def test_path_normalization_preserves_internal_components(offline, path, expected):
    assert offline.layer4.norm_path(path) == expected


@pytest.mark.parametrize(("wins", "losses", "p"), [
    (0, 0, 1), (3, 3, 1), (6, 0, 2 / 64), (7, 1, 18 / 256),
])
def test_mcnemar_two_sided_binomial_tail(offline, wins, losses, p):
    exact = offline.layer4.mcnemar_exact
    assert exact(wins, losses) == exact(losses, wins) == p
