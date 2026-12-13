"""All operational assertions use the real pinned release. Mutations are software tests only."""

from pathlib import Path

import pytest

from relay.contracts import Contract
from relay.ingest import ingest

PROJECT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def contract():
    return Contract.load(PROJECT)


@pytest.fixture(scope="session")
def source(root):
    return root.parent


@pytest.fixture(scope="session")
def engine_store(tmp_path_factory, source, contract):
    store = tmp_path_factory.mktemp("real-data-engine")
    ingest(source, store, contract)
    return store
