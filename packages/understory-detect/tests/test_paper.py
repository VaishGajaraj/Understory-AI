"""Paper packaging: figures come from reports only, and Croissant stays loadable."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import yaml
from understory_detect import paper

ROW_KEYS = {
    "event_precision": 1.0,
    "event_recall": 0.5,
    "synthetic": True,
}


def _comparison(names: list[tuple[str, str]]) -> dict[str, Any]:
    return {"rows": [{"benchmark": b, "detector": f"{d} 0.1.0", **ROW_KEYS} for b, d in names]}


def _write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))


def _injection() -> dict[str, Any]:
    classes = []
    for detector in ("v0-filters", "v1-physics"):
        for setting in (paper.REFERENCE_SETTING, paper.ONE_PASS_SETTING):
            for recovery in ("persistent", "drop-recover"):
                for area, p in ((2.0, 0.0), (8.0, 0.67), (30.0, 1.0)):
                    classes.append(
                        {
                            "detector": detector,
                            "setting": setting,
                            "shape": "blob",
                            "fill": 1.0,
                            "recovery": recovery,
                            "area_ha": area,
                            "p_detect": p,
                        }
                    )
    sweep = [
        {
            "detector": d,
            "setting": s,
            "implant_recall": 0.2,
            "background_per_100km2_per_pass": 0.0,
        }
        for d in ("v0-filters", "v1-physics")
        for s in (paper.REFERENCE_SETTING, paper.ONE_PASS_SETTING)
    ]
    return {"grid": {"replicates": 3}, "classes": classes, "threshold_sweep": sweep}


def _evidence() -> dict[str, Any]:
    def series(jump_at: int) -> list[dict[str, Any]]:
        return [
            {
                "pair": i,
                "date": f"2026-01-{i + 1:02d}",
                "temporal_baseline_days": 12.0,
                "contrast": 0.3 if i >= jump_at else 0.0,
                "z_median": 4.0 if i == jump_at else 0.1,
            }
            for i in range(10)
        ]

    return {
        "polygons": [
            {
                "id": "gap-clearing",
                "properties": {"status": "confirmed"},
                "onset_pair": 4,
                "series": series(4),
            },
            {
                "id": "rain",
                "properties": {"status": "rejected"},
                "onset_pair": None,
                "series": series(6),
            },
        ]
    }


def _benchmarks(root: Path) -> Path:
    bench = root / "benchmarks"
    _write(
        bench / "synthetic-geometry/reports/comparison.json",
        _comparison([("geometry-stress-v0", "v0-filters"), ("geometry-stress-v1", "v1-physics")]),
    )
    _write(
        bench / "synthetic-reference/reports/comparison.json",
        _comparison([("reference-v1", "v1-physics")]),
    )
    _write(
        bench / "synthetic-priors/reports/comparison.json",
        _comparison([("priors-v1-fitted", "v1-physics")]),
    )
    _write(bench / "synthetic-injection/reports/injection.json", _injection())
    _write(bench / "synthetic-geometry/reports/evidence-stress.json", _evidence())
    for k, site in enumerate(paper.REAL_SITES):
        _write(root / "results/public-coherence" / f"{site}.json", _real(site, k))
    _write(root / "results/public-coherence/matched-calibration.json", _choice())
    _write(
        root / "results/public-coherence/two-signal-watch.json",
        {
            "sites": [
                {"site": s, "coherence watch": 0.4, "both watch": 0.5} for s in paper.REAL_SITES
            ]
        },
    )
    _write(
        root / "results/public-coherence/two-signal-sequential.json",
        {
            "sites": [
                {
                    "site": s,
                    "coherence cleaned-watch": {"recall": 0.2, "false_alarm": 0.005},
                    "both cleaned-watch": {"recall": 0.3, "false_alarm": 0.005},
                }
                for s in paper.REAL_SITES
            ]
        },
    )
    _write(
        root / "results/public-coherence/clearing-persistence.json",
        {
            "sites": [
                {
                    "site": s,
                    "winter": {
                        "chance, stable forest": 0.02,
                        "by year [cells, open share]": {
                            "2005": [300, 0.4],
                            "2019": [300, 0.7],
                            "2020": [300, 0.1],
                            "2022": [300, 0.02],
                        },
                    },
                }
                for s in paper.REAL_SITES
            ]
        },
    )
    _write(
        root / "results/public-coherence/alert-anatomy.json",
        {
            "sites": [
                {
                    "site": s,
                    "all alerts": {"share of alerts on 2020 loss": 0.1},
                    "dropping cells open in winter": {"share of alerts on 2020 loss": 0.2},
                    "inside a 2019 forest mask": {"share of alerts on 2020 loss": 0.6},
                }
                for s in paper.REAL_SITES
            ]
        },
    )
    _write(
        root / "results/public-coherence/patch-filter.json",
        {
            "sites": [
                {
                    "site": s,
                    "same false-alarm rate": {
                        k: {"2020 clearings found": found}
                        for k, found in (("1", 0.5), ("4", 0.55), ("8", 0.45))
                    },
                }
                for s in paper.REAL_SITES
            ]
        },
    )
    _write(
        root / "results/public-coherence/cell-size.json",
        {
            "sites": [
                {
                    "site": s,
                    "by cell size": {
                        k: {"at least half lost": share}
                        for k, share in (("56 m", 0.9), ("83 m", 0.8), ("111 m", 0.7))
                    },
                }
                for s in paper.REAL_SITES
            ]
        },
    )
    _write(
        root / "results/public-coherence/operating-points.json",
        {
            "sites": [
                {
                    "site": s,
                    "points": [
                        {
                            "false alarm rate": rate,
                            "recall": recall,
                            "share of alerts on 2020 clearing": share,
                        }
                        for rate, recall, share in ((0.01, 0.6, 0.5), (0.001, 0.3, 0.8))
                    ],
                }
                for s in paper.REAL_SITES
            ]
        },
    )
    _write(
        root / "results/public-coherence/standing-labels.json",
        {
            "sites": [
                {
                    "site": s,
                    "trials": [
                        {
                            "labelled cells": 16000,
                            "false alarm rate": 0.001,
                            "clean labels": {"median false alarms": 0.001, "mean recall": 0.4},
                            "standing last year": {
                                "median false alarms": 0.0003,
                                "mean recall": 0.05,
                            },
                            "standing last year, trimmed": {
                                "median false alarms": 0.01,
                                "mean recall": 0.45,
                            },
                        }
                    ],
                }
                for s in paper.REAL_SITES
            ]
        },
    )
    _write(
        root / "results/public-coherence/label-audit.json",
        {
            "sites": [
                {
                    "site": s,
                    "trials": [
                        {
                            "false alarm rate": 0.001,
                            "unchecked": {"median false alarms": 0.0003, "mean recall": 0.05},
                            "top 64x checked": {
                                "median false alarms": 0.0009,
                                "mean recall": 0.3,
                            },
                            "clean labels": {"median false alarms": 0.001, "mean recall": 0.35},
                        }
                    ],
                }
                for s in paper.REAL_SITES
            ]
        },
    )
    _write(
        root / "results/public-coherence/cloud-correction.json",
        {
            "sites": [
                {
                    "site": s,
                    "trials": [
                        {
                            "false alarm rate": 0.001,
                            "half hidden, dropped": {
                                "median false alarms": 0.002,
                                "mean recall": 0.38,
                            },
                            "half hidden, dropped and corrected": {
                                "median false alarms": 0.0011,
                                "mean recall": 0.32,
                            },
                            "clean labels": {"median false alarms": 0.0011, "mean recall": 0.35},
                        }
                    ],
                }
                for s in paper.REAL_SITES
            ]
        },
    )
    _write(
        root / "results/public-coherence/dating-lag.json",
        {
            "sites": [
                {
                    "site": s,
                    "rates": [
                        {
                            "false alarm rate": 0.001,
                            "false alarms, times the target": 1.2,
                            "with the lag rule, times the target": 1.0,
                            "share of false alarms": {
                                "cut next year, first flagged in the fall": 0.15,
                                "cut next year, first flagged earlier": 0.05,
                                "cut two or three years on": 0.05,
                                "partly lost later": 0.05,
                                "no loss through 2023": 0.7,
                            },
                        }
                    ],
                }
                for s in paper.REAL_SITES
            ]
        },
    )
    return bench


def _choice() -> dict[str, Any]:
    def direction(plain_fa: float) -> dict[str, float]:
        return {
            "plain year-end false_alarm": plain_fa,
            "self year-end false_alarm": 0.008,
            "plain year-end recall": 0.6,
            "self year-end recall": 0.4,
        }

    return {
        "sites": [
            {
                "site": site,
                "east-sets-west": direction(0.01 * (k + 1)),
                "west-sets-east": direction(0.005),
            }
            for k, site in enumerate(paper.REAL_SITES)
        ]
    }


def _real(site: str, k: int) -> dict[str, Any]:
    def history(level: float) -> dict[str, Any]:
        return {
            "seasons": {
                season: {"coherence": {"12": {"n": 500, "mean": level + 0.01 * j, "median": level}}}
                for j, season in enumerate(paper.REAL_SEASONS)
            }
        }

    histories = {
        key: history(0.05 * (i + 1) + 0.01 * k) for i, (key, _) in enumerate(paper.REAL_HISTORIES)
    }
    bins = [
        {"loss_share": [0.05, 0.5], "n": 300, "recall": 0.1 + 0.01 * k, "median_cleared_ha": 0.2},
        {"loss_share": [0.5, 1.0], "n": 300, "recall": 0.8, "median_cleared_ha": 0.6},
    ]
    point = {"target_false_alarm_rate": 0.01, "threshold": 0.1, "false_alarm_rate": 0.009}
    detection = {"by_loss_share": {"fall": {"operating_points": [{**point, "bins": bins}]}}}
    return {"site": site, "groups": {"loss-history": histories}, "detection": detection}


def test_every_figure_is_drawn_from_reports(tmp_path: Path) -> None:
    bench = _benchmarks(tmp_path)
    manifest = paper.build_figures(bench, tmp_path / "figures")

    assert [f["status"] for f in manifest["figures"]] == ["drawn"] * len(paper.FIGURE_NAMES)
    for entry in manifest["figures"]:
        svg = (tmp_path / "figures" / entry["svg"]).read_text()
        root = ET.fromstring(svg)
        assert root.tag.endswith("svg")
        assert root.find("{http://www.w3.org/2000/svg}title") is not None
        data = (tmp_path / "figures" / entry["data"]).read_text().splitlines()
        assert len(data) > 1
        for source in entry["inputs"]:
            assert len(source["sha256"]) == 64
            assert source["path"].startswith(("benchmarks/", "results/"))


def test_plotted_values_are_the_report_values(tmp_path: Path) -> None:
    bench = _benchmarks(tmp_path)
    figure = paper.detector_comparison(bench)
    assert figure is not None
    assert {r["benchmark"] for r in figure.rows} == {
        "geometry-stress-v0",
        "geometry-stress-v1",
        "reference-v1",
        "priors-v1-fitted",
    }
    assert all(r["event_recall"] == 0.5 for r in figure.rows)


def test_figures_are_byte_identical_across_runs(tmp_path: Path) -> None:
    bench = _benchmarks(tmp_path)
    paper.build_figures(bench, tmp_path / "a")
    paper.build_figures(bench, tmp_path / "b")
    for path in sorted((tmp_path / "a").iterdir()):
        assert path.read_bytes() == (tmp_path / "b" / path.name).read_bytes()


def test_missing_report_is_listed_not_guessed(tmp_path: Path) -> None:
    bench = _benchmarks(tmp_path)
    (bench / "synthetic-injection/reports/injection.json").unlink()
    manifest = paper.build_figures(bench, tmp_path / "figures")
    status = {f["name"]: f["status"] for f in manifest["figures"]}
    assert status["injection-detectability"] == "missing"
    assert status["threshold-sweep"] == "missing"
    assert not (tmp_path / "figures" / "injection-detectability.svg").exists()
    code = paper.main(
        ["figures", "--benchmarks", str(bench), "--out", str(tmp_path / "f2"), "--require-all"]
    )
    assert code == 1


def test_evidence_figure_prefers_the_named_polygons(tmp_path: Path) -> None:
    bench = _benchmarks(tmp_path)
    figure = paper.polygon_evidence(bench)
    assert figure is not None
    assert [r["polygon_id"] for r in figure.rows][:1] == ["gap-clearing"]
    assert {r["status"] for r in figure.rows} == {"confirmed", "rejected"}


def test_nice_ticks_cover_the_range_with_round_steps() -> None:
    assert paper.nice_ticks(0, 15) == [0, 5, 10, 15]
    ticks = paper.nice_ticks(-0.03, 0.43)
    assert ticks[0] <= -0.03 and ticks[-1] >= 0.43
    steps = {round(b - a, 6) for a, b in zip(ticks, ticks[1:], strict=False)}
    assert len(steps) == 1


def _croissant_repo(root: Path) -> tuple[Path, Path, Path]:
    bench = root / "benchmarks" / "demo"
    bench.mkdir(parents=True)
    (bench / "aoi.yaml").write_text(
        yaml.safe_dump({"name": "demo", "description": "Demo region", "biome": "synthetic"})
    )
    labels = bench / "data" / "labels.geojson"
    labels.parent.mkdir()
    labels.write_text(json.dumps({"type": "FeatureCollection", "features": []}))
    (bench / "config.yaml").write_text(
        yaml.safe_dump(
            {"name": "demo", "labels": "data/labels.geojson", "stack_store": "data/demo.zarr"}
        )
    )
    citation = root / "CITATION.cff"
    citation.write_text(
        yaml.safe_dump(
            {
                "title": "Demo benchmark",
                "version": "0.0.1",
                "repository-code": "https://example.org/demo",
                "authors": [{"given-names": "A", "family-names": "Person"}],
            }
        )
    )
    rai = root / "rai.yaml"
    rai.write_text(yaml.safe_dump({key: "stated" for key in paper.RAI_FIELDS}))
    return root / "benchmarks", citation, rai


def test_croissant_lists_labels_with_hashes_and_validates(tmp_path: Path) -> None:
    benchmarks, citation, rai = _croissant_repo(tmp_path)
    document = paper.build_croissant(benchmarks, citation, rai=rai)

    assert paper.validate_croissant(document) == []
    assert document["conformsTo"] == "http://mlcommons.org/croissant/1.0"
    files = {d["@id"]: d for d in document["distribution"]}
    label = files["demo/labels.geojson"]
    assert label["sha256"] == paper.sha256_file(benchmarks / "demo/data/labels.geojson")
    # Not tracked by git here, so it is named by path rather than by a URL that would 404.
    assert label["contentUrl"] == "benchmarks/demo/data/labels.geojson"
    assert files["demo/demo.zarr"]["includes"] == "benchmarks/demo/data/demo.zarr/**"
    fields = document["recordSet"][0]["field"]
    assert {f["source"]["fileObject"]["@id"] for f in fields} == {"demo/labels.geojson"}


def test_croissant_without_rai_fields_fails_validation(tmp_path: Path) -> None:
    benchmarks, citation, _ = _croissant_repo(tmp_path)
    document = paper.build_croissant(benchmarks, citation, rai=None)
    problems = paper.validate_croissant(document)
    assert "missing rai:dataLimitations" in problems


def test_repository_rai_file_covers_every_field() -> None:
    rai = Path(__file__).resolve().parents[3] / "paper" / "rai.yaml"
    data = yaml.safe_load(rai.read_text())
    assert set(paper.RAI_FIELDS) <= set(data)
    assert data["hasSyntheticData"] is True
