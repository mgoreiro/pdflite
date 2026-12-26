# PDF Lite - aligera PDFs.
# Copyright (C) 2026 Miguel González Oreiro
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas de instancia única y diagnóstico."""
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import diag  # noqa: E402
import instance  # noqa: E402
import settings  # noqa: E402


@pytest.fixture(autouse=True)
def private_config(tmp_path, monkeypatch):
    for var in ("APPDATA", "XDG_CONFIG_HOME", "HOME", "USERPROFILE"):
        monkeypatch.setenv(var, str(tmp_path))
    assert str(tmp_path) in settings.config_dir() or sys.platform == "darwin"
    if sys.platform == "darwin":                     # macOS usa ~/Library/...
        monkeypatch.setattr(settings, "config_dir", lambda: str(tmp_path / "cfg"))


def test_first_instance_becomes_primary_and_second_forwards():
    server, forwarded = instance.acquire([])
    assert server is not None and forwarded is False
    try:
        server2, forwarded2 = instance.acquire(["demo.pdf", "otro.pdf"])
        assert server2 is None and forwarded2 is True
        got = server.inbox.get(timeout=3)
        assert [os.path.basename(p) for p in got] == ["demo.pdf", "otro.pdf"]
        assert all(os.path.isabs(p) for p in got)           # rutas absolutas
    finally:
        server.close()
    assert not os.path.exists(instance._info_path())         # al cerrar se limpia
    # sin instancia previa, un nuevo arranque vuelve a ser principal
    s3, f3 = instance.acquire([])
    assert s3 is not None and not f3
    s3.close()


def test_wrong_token_is_rejected():
    server, _ = instance.acquire([])
    try:
        info = json.load(open(instance._info_path(), encoding="utf-8"))
        import socket
        with socket.create_connection(("127.0.0.1", info["port"]), timeout=2) as s:
            s.sendall(json.dumps({"token": "falso", "paths": ["x.pdf"]}).encode() + b"\n")
            assert s.recv(8) == b""                          # cierra sin confirmar
        assert server.inbox.empty()
    finally:
        server.close()


def test_stale_info_file_is_ignored():
    os.makedirs(settings.config_dir(), exist_ok=True)
    with open(instance._info_path(), "w", encoding="utf-8") as f:
        json.dump({"port": 9, "token": "t", "pid": 1}, f)    # nadie escucha ahí
    server, forwarded = instance.acquire([])
    assert server is not None and not forwarded
    server.close()


def test_stale_lock_is_cleared():
    os.makedirs(settings.config_dir(), exist_ok=True)
    open(instance._lock_path(), "w").close()
    old = os.path.getmtime(instance._lock_path()) - 60
    os.utime(instance._lock_path(), (old, old))
    server, _ = instance.acquire([])
    assert server is not None
    server.close()


def test_diag_redacts_home_and_includes_versions(monkeypatch):
    diag.setup()
    diag.log.error("fallo en %s", os.path.join(os.path.expanduser("~"), "secreto.pdf"))
    for h in diag.log.handlers:
        h.flush()
    text = diag.info_text("9.9.9", "es")
    assert "PDF Lite: 9.9.9" in text and "PyMuPDF:" in text
    assert os.path.expanduser("~") not in text or os.path.expanduser("~") == "~"
