from pathlib import Path

import pytest

V3 = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def data_dir() -> Path:
    """The committed data folder, v3/data/."""
    return V3 / "data"


@pytest.fixture(scope="session")
def built() -> dict[str, str]:
    """Every data file as the pipeline builds it now, keyed by path under v3/data/."""
    from och_pipeline.study import build

    return build.build_all()


class _NoBigQuery:
    def __init__(self, *a, **k):
        raise RuntimeError("tests never reach BigQuery: pass a stand-in client")


@pytest.fixture(autouse=True)
def _no_bigquery(monkeypatch):
    """A session with Google credentials must not bill a query from a test (2026-12-13: a
    select test ran the real recall draw, about $0.23 each run)."""
    from och_pipeline.news import bqclient

    monkeypatch.setattr(bqclient, "BigQuery", _NoBigQuery)
