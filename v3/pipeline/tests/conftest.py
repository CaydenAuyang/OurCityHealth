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
