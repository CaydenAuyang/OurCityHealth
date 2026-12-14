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


_PROXY_VARS = ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy")


def _proxy_ports() -> set[int]:
    import os
    import urllib.parse

    out = set()
    for name in _PROXY_VARS:
        v = os.environ.get(name)
        if v:
            try:
                port = urllib.parse.urlsplit(v if "//" in v else f"//{v}").port
            except ValueError:
                port = None
            if port:
                out.add(port)
    return out


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    """Tests reach only this machine. A cloud session holds live keys for BigQuery, the
    private bucket and four model providers, so a test that misses a stand-in must fail
    rather than call out (2026-12-13 break pass). The proxy variables are cleared and the
    proxy's own port refused, since a request through a local proxy leaves the machine."""
    import ipaddress
    import socket

    proxy_ports = _proxy_ports()
    for name in _PROXY_VARS:
        monkeypatch.delenv(name, raising=False)
    real_connect, real_connect_ex = socket.socket.connect, socket.socket.connect_ex

    def check(sock, address):
        if sock.family not in (socket.AF_INET, socket.AF_INET6):
            return
        host, port = address[0], address[1]
        try:
            loopback = ipaddress.ip_address(host).is_loopback
        except ValueError:
            loopback = host == "localhost"
        if not loopback or port in proxy_ports:
            raise RuntimeError(f"tests never use the network: a test tried {host}:{port}")

    def connect(sock, address):
        check(sock, address)
        return real_connect(sock, address)

    def connect_ex(sock, address):
        check(sock, address)
        return real_connect_ex(sock, address)

    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)


@pytest.fixture(autouse=True)
def _no_repo_cost_log(monkeypatch, tmp_path):
    """The Jev labelers read the committed cost log as a floor under their spend (break pass,
    2026-12-14). A test reads an empty log of its own, never the repo's, so the real pilot and
    tuning spend do not leak into a made-up folder's budget."""
    from och_pipeline.news import run_jev

    monkeypatch.setattr(run_jev, "COST_LOG", tmp_path / "model_costs.csv", raising=False)
