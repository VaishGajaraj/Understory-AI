"""Download the three sources into data/raw/<source>/ and log each file for the manifest.

Every source can also be filled by hand: put the files in data/raw/<source>/ and run
`aid-ledger manifest`. That is the fallback when an endpoint changes or a network blocks it.
"""

from __future__ import annotations

import json
import shutil
import time
import urllib.parse
import urllib.request
from pathlib import Path

from aid_ledger.manifest import log_fetch

USER_AGENT = "sudan-aid-ledger/0.1 (open research; +https://github.com)"
TIMEOUT = 120


def _request(url: str, data: dict | None = None) -> urllib.request.Request:
    body = json.dumps(data).encode() if data is not None else None
    headers = {"User-Agent": USER_AGENT}
    if body is not None:
        headers["Content-Type"] = "application/json"
    return urllib.request.Request(url, data=body, headers=headers)


def _json(url: str, data: dict | None = None) -> dict:
    with urllib.request.urlopen(_request(url, data), timeout=TIMEOUT) as resp:
        return json.loads(resp.read().decode())


def _download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(_request(url), timeout=TIMEOUT) as resp, tmp.open("wb") as fh:
        shutil.copyfileobj(resp, fh, length=1 << 20)
    tmp.replace(dest)
    return dest


def usaspending(cfg: dict, raw_dir: Path, poll_seconds: int = 15, max_wait: int = 3600) -> Path:
    """Ask USAspending's bulk download API for prime awards in the country, then fetch the zip."""
    scope, src = cfg["scope"], cfg["sources"]["usaspending"]
    request = {
        "filters": {
            "prime_award_types": src["prime_award_types"],
            "agencies": [
                {"type": "awarding", "tier": "toptier", "name": name} for name in scope["agencies"]
            ],
            "date_type": "action_date",
            "date_range": {
                "start_date": f"{scope['first_fiscal_year'] - 1}-10-01",
                "end_date": f"{scope['last_fiscal_year']}-09-30",
            },
            "place_of_performance_locations": [{"country": scope["iso3"]}],
        },
        "file_format": "csv",
    }
    job = _json(src["bulk_download_api"], request)
    status_url, file_url = job.get("status_url"), job.get("file_url")
    waited = 0
    while status_url:
        status = _json(status_url)
        if status.get("status") == "finished":
            file_url = status.get("file_url") or file_url
            break
        if status.get("status") == "failed":
            raise RuntimeError(f"USAspending download failed: {status.get('message')}")
        if waited >= max_wait:
            raise TimeoutError(f"USAspending download not ready after {max_wait}s: {status_url}")
        time.sleep(poll_seconds)
        waited += poll_seconds
    if not file_url:
        raise RuntimeError(f"USAspending returned no file_url: {job}")
    name = Path(urllib.parse.urlparse(file_url).path).name or "usaspending.zip"
    dest = _download(file_url, raw_dir / "usaspending" / name)
    log_fetch(raw_dir, dest, file_url, src["license"])
    return dest


def fagov(cfg: dict, raw_dir: Path) -> Path:
    """Try each configured URL for the complete dataset (several GB) until one works."""
    src = cfg["sources"]["fagov"]
    errors = []
    for url in src["complete_dataset_urls"]:
        name = Path(urllib.parse.urlparse(url).path).name or "fagov_complete"
        try:
            dest = _download(url, raw_dir / "fagov" / name)
        except OSError as exc:
            errors.append(f"{url}: {exc}")
            continue
        log_fetch(raw_dir, dest, url, src["license"])
        return dest
    raise RuntimeError("ForeignAssistance.gov: every URL failed:\n  " + "\n  ".join(errors))


def iati(cfg: dict, raw_dir: Path) -> list[Path]:
    """Look up each IATI Registry package and download its activity XML."""
    src = cfg["sources"]["iati"]
    out = []
    for package in src["packages"]:
        meta = _json(src["registry_package_api"] + urllib.parse.quote(package))
        resources = meta.get("result", {}).get("resources", [])
        if not resources:
            raise RuntimeError(f"IATI Registry: package {package} has no resources")
        url = resources[0]["url"]
        dest = _download(url, raw_dir / "iati" / f"{package}.xml")
        log_fetch(raw_dir, dest, url, src["license"])
        out.append(dest)
    return out


FETCHERS = {"usaspending": usaspending, "fagov": fagov, "iati": iati}
