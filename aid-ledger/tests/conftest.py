import shutil
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def cfg() -> dict:
    with (ROOT / "config" / "sudan.toml").open("rb") as fh:
        return tomllib.load(fh)


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    """A copy of the synthetic raw files, so tests can write derived files beside them."""
    shutil.copytree(FIXTURES / "raw", tmp_path / "raw")
    return tmp_path


@pytest.fixture
def aliases() -> Path:
    return ROOT / "config" / "partner_aliases.csv"
