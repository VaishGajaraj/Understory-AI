import numpy as np
from understory_core.optical_label_sensitivity import labels, months_at


def test_months_at_keeps_known_months_under_threshold():
    noise = [0.01, None, 0.03, 0.2, *[0.5] * 8]
    assert months_at(noise, 0.02) == [0]
    assert months_at(noise, 0.05) == [0, 2]
    assert months_at(noise, 1.0) == [0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]


def test_strict_rule_needs_every_second_half_look_bare():
    bare = np.zeros((12, 2), np.uint8)
    veg = np.zeros((12, 2), np.uint8)
    veg[0] = 1  # green before, both cells
    bare[6] = [2, 1]
    veg[6] = [0, 1]  # cell 1: one bare, one green after
    forest = np.ones(2, bool)
    maj, _ = labels(bare, veg, [0, 6], forest, "majority")
    strict, _ = labels(bare, veg, [0, 6], forest, "strict")
    assert maj.tolist() == [True, True]
    assert strict.tolist() == [True, False]


def test_no_labels_without_months_in_both_halves():
    bare = np.zeros((12, 1), np.uint8)
    veg = np.ones((12, 1), np.uint8)
    clearing, stable = labels(bare, veg, [0, 1], np.ones(1, bool), "majority")
    assert not clearing.any() and not stable.any()


def test_whitepaper_table_matches_the_result_file() -> None:
    """Section 4.75's lowest, median and highest gap per setting, read from the result."""
    import json
    import re
    import statistics
    from collections import defaultdict
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    result = json.loads(
        (root / "results/public-coherence/optical-label-sensitivity.json").read_text()
    )
    gaps: dict[tuple[float, str], list[float]] = defaultdict(list)
    for site in result["sites"]:
        for row in site.get("settings", []):
            if row["gap, points"] is not None:
                gaps[(row["threshold"], row["rule"])].append(row["gap, points"])
    names = {"2 %": 0.02, "5 %": 0.05, "5 % (section 4.73)": 0.05, "10 %": 0.1, "every month": 1.0}
    doc = (root / "docs/WHITEPAPER.md").read_text()
    pattern = r"^\| (.+?) \| (majority|strict) \| (\d+) \| (−?[\d.]+) · (−?[\d.]+) · (−?[\d.]+) \|$"
    rows = re.findall(pattern, doc, flags=re.M)
    assert len(rows) == 8
    for name, rule, n, low, mid, high in rows:
        values = gaps[(names[name], rule)]
        printed = [float(v.replace("−", "-")) for v in (low, mid, high)]
        assert int(n) == len(values)
        assert printed == [min(values), round(statistics.median(values), 1), max(values)]
