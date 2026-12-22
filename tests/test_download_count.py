"""받아 간 사람 세기 (#696) — 서버가 클라이언트 묶음을 내줄 때 그 계정에 한 줄을 남긴다.

클라이언트가 스스로 보내는 신호는 없다. 서버가 이미 받는 요청(설치·casebook-update 가 받아 가는
client.tar.gz)만 센다. 묶음이 아닌 것(install.sh·화면·윈도우 지시문)과 거절된 요청은 세지 않는다.
"""
from __future__ import annotations

import pytest

from tests.conftest import FakeLLM, FakeSearch, _build_app


@pytest.fixture
def door():
    pytest.importorskip("mcp")
    from starlette.testclient import TestClient

    from casebook.adapters.mcp_server import build_http_app, mint_token
    cb = _build_app(FakeLLM(), FakeSearch())
    with TestClient(build_http_app(cb), raise_server_exceptions=False) as c:
        c.token_path = "/mcp/" + mint_token(cb, "tester@example.test")
        c.cb = cb
        c.uid = cb.db.get_by("user", "email", "tester@example.test")["id"]
        yield c


def _downloads(door):
    from casebook.core import reads
    reads.ensure(door.cb.db)
    return door.cb.db.conn.execute(
        "SELECT user_id, detail FROM read_log WHERE kind='client_download' ORDER BY id").fetchall()


def test_묶음을_받아_가면_그_계정에_모드와_함께_한_줄(door):
    assert door.get(f"{door.token_path}/client.tar.gz?mode=local").status_code == 200
    assert door.get(f"{door.token_path}/client.tar.gz").status_code == 200
    assert [tuple(r) for r in _downloads(door)] == [(door.uid, "local"), (door.uid, "thin")]


def test_묶음이_아닌_것과_거절된_요청은_세지_않는다(door):
    for name in ("install.sh", "ui", "windows.md"):
        assert door.get(f"{door.token_path}/{name}").status_code == 200
    assert door.get("/mcp/badtoken/client.tar.gz").status_code == 401
    assert _downloads(door) == []
