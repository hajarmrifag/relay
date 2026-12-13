import sys
from pathlib import Path

import pytest

from relay.contracts import Contract
from relay.ingest import ingest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


@pytest.fixture(scope="session")
def root():
    path = ROOT / ".local/datasets/moroop-1.1.0/data"
    if not path.exists():
        pytest.fail("Pinned data missing. Run python scripts/download_data.py first.")
    return path


@pytest.fixture(scope="session")
def contract():
    return Contract.load(ROOT)


@pytest.fixture(scope="session")
def source(root):
    return root.parent


@pytest.fixture(scope="session")
def engine_store(tmp_path_factory, source, contract):
    store = tmp_path_factory.mktemp("real-data-engine")
    ingest(source, store, contract)
    return store
