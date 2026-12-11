import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


@pytest.fixture(scope="session")
def root():
    path = ROOT / ".local/datasets/moroop-1.1.0/data"
    if not path.exists():
        pytest.fail("Pinned data missing. Run python scripts/download_data.py first.")
    return path
