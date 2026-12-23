"""Guard: every cut-off set at a false-alarm rate goes through ``understory_core.thresholds``.

Two older patterns each made a study run below its stated rate, because cells
tied at the cut-off were never flagged (see docs/VALIDATION.md, December 19,
2026). This test fails if either comes back, read off the syntax tree so that
spacing, line breaks and variable names cannot hide it:

- a cut-off taken as a quantile or percentile at a rate outside ``thresholds.py``;
- ``score > t`` where ``t`` came from ``calibrate`` or ``recall_at_rate``, in a
  function that never looks at the cells equal to ``t``.

Cut-offs found by a search that keeps a grouped map at or under the rate
(patch filter, ring growth) use neither pattern and are allowed.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "understory_core"
QUANTILES = {"quantile", "nanquantile", "percentile", "nanpercentile"}
CALIBRATORS = {"calibrate", "_calibrate", "recall_at_rate", "weighted_threshold"}


def _name(node: ast.AST) -> str:
    """The last part of a name: ``np.quantile`` and ``quantile`` are both ``quantile``."""
    return node.attr if isinstance(node, ast.Attribute) else getattr(node, "id", "")


def quantiles_at_a_rate(tree: ast.AST) -> list[int]:
    """Lines with a quantile whose arguments name a rate."""
    return [
        call.lineno
        for call in ast.walk(tree)
        if isinstance(call, ast.Call)
        and _name(call.func) in QUANTILES
        and any("rate" in _name(n).lower() for arg in call.args[1:] for n in ast.walk(arg))
    ]


def strict_cuts(tree: ast.AST) -> list[int]:
    """Lines that flag above a calibrated threshold and forget the cells tied at it."""
    hits = []
    for function in ast.walk(tree):
        if not isinstance(function, ast.FunctionDef):
            continue
        thresholds = set()
        for node in ast.walk(function):
            if isinstance(node, ast.Assign) and any(
                isinstance(c, ast.Call) and _name(c.func) in CALIBRATORS
                for c in ast.walk(node.value)
            ):
                for target in node.targets:
                    first = target.elts[0] if isinstance(target, ast.Tuple) else target
                    thresholds.add(_name(first))
        thresholds -= {"", "_"}
        compares = [n for n in ast.walk(function) if isinstance(n, ast.Compare)]
        tied = {
            _name(side)
            for c in compares
            if isinstance(c.ops[0], ast.Eq)
            for side in (c.left, *c.comparators)
        }
        for c in compares:
            above = c.comparators[0] if isinstance(c.ops[0], ast.Gt) else None
            below = c.left if isinstance(c.ops[0], ast.Lt) else None
            cut = _name(above or below) if (above or below) is not None else ""
            if cut in thresholds and cut not in tied:
                hits.append(c.lineno)
    return hits


def _scan(check) -> list[str]:
    return [
        f"{p.name}:{line}"
        for p in sorted(SRC.glob("*.py"))
        if p.name != "thresholds.py"
        for line in check(ast.parse(p.read_text()))
    ]


def test_no_cut_off_is_a_plain_quantile_at_the_rate():
    hits = _scan(quantiles_at_a_rate)
    assert not hits, f"use thresholds.calibrate instead: {hits}"


def test_no_map_drops_the_tied_cells_that_its_recall_counts():
    hits = _scan(strict_cuts)
    assert not hits, f"draw the map with thresholds.flag: {hits}"


@pytest.mark.parametrize(
    "code",
    [
        "np.quantile(neg, 1 - rate)",
        "np.quantile(score[stable].ravel(), 1 - FALSE_ALARM_RATE)",
        "np.quantile(neg, 1.0 - cfg.rate)",
        "np.percentile(\n    neg,\n    100 * (1 - rate),\n)",
    ],
)
def test_the_guard_sees_a_quantile_however_it_is_written(code):
    assert quantiles_at_a_rate(ast.parse(code))


@pytest.mark.parametrize("cut", ["score > agreed", "agreed < score"])
@pytest.mark.parametrize("source", ["calibrate(neg, 0.01)", "recall_at_rate(pos, neg, 0.01)"])
def test_the_guard_sees_a_strict_cut_whatever_the_threshold_is_called(cut, source):
    body = f"def f(score, neg, pos):\n    agreed, share = {source}\n    x = 1\n    y = 2\n"
    assert strict_cuts(ast.parse(body + f"    return {cut}\n"))
    counted = body + f"    return ({cut}) | ((score == agreed) & draw)\n"
    assert not strict_cuts(ast.parse(counted)), "ties counted is the right pattern"
