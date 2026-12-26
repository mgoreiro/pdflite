# PDF Lite - aligera PDFs.
# Copyright (C) 2026 Miguel González Oreiro
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas de la interfaz con una ventana real (en CI se ejecutan bajo Xvfb)."""
import os
import queue
import sys
import time
import types

import pytest

tk = pytest.importorskip("tkinter")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

import settings  # noqa: E402
from test_core import make_pdf, make_scan  # noqa: E402


@pytest.fixture
def app(tmp_path, monkeypatch):
    for var in ("APPDATA", "XDG_CONFIG_HOME", "HOME", "USERPROFILE"):
        monkeypatch.setenv(var, str(tmp_path / "home"))
    if sys.platform == "darwin":
        monkeypatch.setattr(settings, "config_dir", lambda: str(tmp_path / "cfg"))
    import app as appmod
    monkeypatch.setattr(appmod.updater, "check_latest", lambda current: None)
    import i18n
    settings.save({**settings.DEFAULTS, "lang": "es"})      # no depender del idioma del sistema
    i18n.set_lang("es")
    try:
        a = appmod.App()
    except tk.TclError as e:
        pytest.skip(f"sin pantalla: {e}")
    a.cfg["lang"] = "es"
    a.update()
    yield a
    try:
        a._shutdown()
    except tk.TclError:
        pass


def pump(a, cond, timeout=60):
    t0 = time.time()
    while not cond():
        a.update()
        time.sleep(0.02)
        assert time.time() - t0 < timeout, "tiempo agotado esperando a la interfaz"
    a.update()


def finish(a):
    pump(a, lambda: not a.busy)


def test_add_folder_recursively_and_detect_scans(app, tmp_path):
    root = tmp_path / "docs"
    (root / "sub").mkdir(parents=True)
    make_pdf(root / "a.pdf", pages=1)
    make_scan(root / "sub" / "escaneo.pdf")
    (root / "notas.txt").write_text("no soy un pdf")
    app.add_paths([str(root)])
    assert sorted(os.path.basename(p) for p in app.files) == ["a.pdf", "escaneo.pdf"]
    pump(app, lambda: len(app.kind) == 2)
    assert app.kind[str(root / "sub" / "escaneo.pdf")] == "scan"
    assert app.kind[str(root / "a.pdf")] == "mixed"
    app.add_paths([str(root)])                              # no duplica
    assert len(app.files) == 2


def test_run_processes_in_parallel_and_reports(app, tmp_path):
    files = [make_pdf(tmp_path / f"d{i}.pdf", pages=1) for i in range(3)]
    app.add_paths(files)
    app.v_preset.set("high")
    app.run()
    assert app.busy
    finish(app)
    for f in files:
        assert os.path.getsize(f.replace(".pdf", "_ligero.pdf")) < os.path.getsize(f)
        assert app.res[f][2] == "ok"
    assert "3 archivo(s)" in app.status.cget("text")
    assert app.last_out and "_ligero" in app.last_out


def test_cancel_stops_quickly_and_leaves_no_partial_files(app, tmp_path):
    files = [make_pdf(tmp_path / f"d{i}.pdf", pages=3) for i in range(6)]
    app.add_paths(files)
    app.v_preset.set("extreme")
    app.run()
    pump(app, lambda: app.prog or app.done)                 # ya hay algo en marcha
    app.cancel()
    t0 = time.time()
    finish(app)
    assert time.time() - t0 < 20
    assert "Cancelado" in app.status.cget("text")
    outs = [f for f in os.listdir(tmp_path) if f.endswith("_ligero.pdf")]
    assert len(outs) == app.done                            # solo los terminados, ninguno a medias


def test_per_file_level_override(app, tmp_path):
    a, b = make_pdf(tmp_path / "a.pdf", pages=1), make_pdf(tmp_path / "b.pdf", pages=1)
    app.add_paths([a, b])
    app.v_preset.set("low")
    app._set_override([b], "extreme")
    assert app.tree.item(b, "values")[2] == "Extrema"
    app.run()
    finish(app)
    assert os.path.getsize(b.replace(".pdf", "_ligero.pdf")) < os.path.getsize(a.replace(".pdf", "_ligero.pdf"))
    app._set_override([b], "")
    assert b not in app.override


def test_replace_mode_keeps_backup(app, tmp_path, monkeypatch):
    import tkinter.messagebox as mb
    monkeypatch.setattr(mb, "askokcancel", lambda *a, **k: True)
    f = make_pdf(tmp_path / "x.pdf", pages=1)
    before = os.path.getsize(f)
    app.add_paths([f])
    app.v_preset.set("high")
    app.v_replace.set(True)
    app.run()
    finish(app)
    assert os.path.getsize(f) < before
    assert os.path.getsize(tmp_path / "x_original.pdf") == before


def test_scan_warning_can_abort(app, tmp_path, monkeypatch):
    import tkinter.messagebox as mb
    asked = []
    monkeypatch.setattr(mb, "askyesno", lambda *a, **k: asked.append(a) or False)
    f = make_scan(tmp_path / "scan.pdf")
    app.add_paths([f])
    pump(app, lambda: app.kind)
    app.v_preset.set("high")
    app.run()
    assert asked and not app.busy                           # preguntó y, al decir no, no procesó
    assert not (tmp_path / "scan_ligero.pdf").exists()


def test_profiles_roundtrip(app, monkeypatch):
    from tkinter import simpledialog
    monkeypatch.setattr(simpledialog, "askstring", lambda *a, **k: "Escaneos")
    app.v_preset.set("high")
    app.v_strip.set(True)
    app.save_profile()
    assert "Escaneos" in app.cfg["profiles"]
    app.v_preset.set("low")
    app.v_strip.set(False)
    app.apply_profile("Escaneos")
    assert app.v_preset.get() == "high" and app.v_strip.get() is True
    app.delete_profile("Escaneos")
    assert "Escaneos" not in app.cfg["profiles"]
    assert "Escaneos" not in settings.load()["profiles"]    # y se guardó en disco


def test_language_and_theme_switch_rebuilds_ui(app, tmp_path):
    app.add_paths([make_pdf(tmp_path / "a.pdf", pages=1)])
    app.v_lang.set("en")
    app._change_lang()
    pump(app, lambda: app.title().endswith("shrink PDFs"))
    assert len(app.tree.get_children()) == 1                # la lista sobrevive al cambio
    app.v_theme.set("dark")
    app._change_theme()
    pump(app, lambda: app.dark)
    app.v_theme.set("light")
    app._change_theme()
    pump(app, lambda: not app.dark)


def test_files_from_other_instance_are_added(app, tmp_path):
    f = make_pdf(tmp_path / "otra.pdf", pages=1)
    app.server = types.SimpleNamespace(inbox=queue.Queue(), close=lambda: None)
    app.server.inbox.put([f])
    pump(app, lambda: app.files)
    assert app.files == [f]


def test_preview_window_renders_both_pages(app, tmp_path):
    f = make_pdf(tmp_path / "p.pdf", pages=2)
    app.add_paths([f])
    app.preview()
    pump(app, lambda: app._prev and app._prev["photos"])
    pv = app._prev
    assert len(pv["photos"]) == 2 and pv["photos"][0].width() > 100
    assert "→" in pv["info"].cget("text")
    pv["page"].set("2")
    app._request_preview()
    pump(app, lambda: pv["total"].cget("text") == "/ 2")


def test_estimate_and_remove_clear(app, tmp_path, monkeypatch):
    import tkinter.messagebox as mb
    shown = []
    monkeypatch.setattr(mb, "showinfo", lambda *a, **k: shown.append(a))
    f = make_pdf(tmp_path / "e.pdf", pages=1)
    app.add_paths([f])
    app.estimate()
    pump(app, lambda: shown)
    assert "Original" in shown[0][1] or "original" in shown[0][1]
    app.tree.selection_set(f)
    app.remove()
    assert not app.files
    app.add_paths([f])
    app.clear()
    assert not app.files and not app.tree.get_children()

def test_selftest_mode(app, tmp_path):
    import app as appmod
    out = tmp_path / "selftest.txt"
    assert appmod.selftest(str(out)) == 0
    assert out.read_text(encoding="utf-8") == "ok"

def test_failed_update_download_offers_manual_page(app, monkeypatch):
    import tkinter.messagebox as mb
    import webbrowser
    asked, opened = [], []
    monkeypatch.setattr(mb, "askyesno", lambda title, msg, **k: asked.append(msg) or True)
    monkeypatch.setattr(webbrowser, "open", lambda url: opened.append(url))
    app._upd_page = "https://github.com/mgoreiro/pdflite/releases/tag/v9.9.9"
    app.q.put(("dlerr", "CERTIFICATE_VERIFY_FAILED", None))
    pump(app, lambda: opened)
    assert opened == [app._upd_page]
    assert "CERTIFICATE_VERIFY_FAILED" in asked[0]