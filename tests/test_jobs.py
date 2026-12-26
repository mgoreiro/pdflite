# PDF Lite - aligera PDFs.
# Copyright (C) 2026 Miguel González Oreiro
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas del ejecutor de procesos (varios PDFs a la vez, cancelar, errores)."""
import os
import sys
import threading
import time

import pymupdf
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

import compressor  # noqa: E402
import jobs  # noqa: E402
from test_core import make_pdf  # noqa: E402


def collect(joblist, workers=2, cancel=None):
    events = []
    cancel = cancel or threading.Event()
    jobs.run_jobs(joblist, lambda k, j, d: events.append((k, os.path.basename(j.src), d)), cancel, workers)
    return events


def kinds(events, name=None):
    return [k for k, n, _ in events if name is None or n == name]


def test_runs_several_files_in_parallel(tmp_path):
    files = [make_pdf(tmp_path / f"f{i}.pdf", pages=1) for i in range(3)]
    jl = [jobs.Job(f, f.replace(".pdf", "_ligero.pdf"), "high") for f in files]
    ev = collect(jl, workers=3)
    assert kinds(ev).count("ok") == 3 and kinds(ev).count("start") == 3
    for f in files:
        assert os.path.getsize(f.replace(".pdf", "_ligero.pdf")) < os.path.getsize(f)
    # el progreso de cada archivo es creciente y llega a 1
    for name in {n for _, n, _ in ev}:
        p = [d for k, n, d in ev if k == "prog" and n == name]
        assert p == sorted(p) and p[-1] == 1.0


def test_errors_are_reported_without_crashing(tmp_path):
    bad = tmp_path / "roto.pdf"
    bad.write_bytes(b"esto no es un pdf")
    good = make_pdf(tmp_path / "ok.pdf", pages=1)
    secret = make_pdf(tmp_path / "secreto.pdf", pages=1, password="x")
    jl = [jobs.Job(str(bad), str(tmp_path / "roto_l.pdf")),
          jobs.Job(good, str(tmp_path / "ok_l.pdf")),
          jobs.Job(secret, str(tmp_path / "sec_l.pdf"))]
    ev = collect(jl)
    assert "err" in kinds(ev, "roto.pdf")
    assert "ok" in kinds(ev, "ok.pdf")
    assert "pw" in kinds(ev, "secreto.pdf")
    assert not (tmp_path / "roto_l.pdf").exists() and not (tmp_path / "sec_l.pdf").exists()


def test_replace_mode_in_worker(tmp_path):
    src = make_pdf(tmp_path / "a.pdf", pages=1)
    before = os.path.getsize(src)
    ev = collect([jobs.Job(src, str(tmp_path / "a_ligero.pdf"), "high", replace=True)])
    assert kinds(ev).count("ok") == 1
    assert os.path.getsize(src) < before
    assert os.path.getsize(tmp_path / "a_original.pdf") == before
    assert not (tmp_path / "a_ligero.pdf").exists()


def test_cancel_kills_running_jobs_quickly(tmp_path):
    files = [make_pdf(tmp_path / f"f{i}.pdf", pages=3) for i in range(6)]
    cancel = threading.Event()
    events = []

    def on_event(kind, job, data):
        events.append(kind)
        if kind == "start":
            threading.Timer(0.05, cancel.set).start()     # cancela nada más empezar

    t0 = time.time()
    jobs.run_jobs([jobs.Job(f, f.replace(".pdf", "_l.pdf"), "extreme") for f in files],
                  on_event, cancel, workers=2)
    assert time.time() - t0 < 15
    assert "cancelled" in events
    assert events.count("start") < 6                     # los pendientes ni se lanzan
    assert not [f for f in os.listdir(tmp_path) if f.endswith("_l.pdf")]


def test_default_workers_bounds():
    assert 1 <= jobs.default_workers() <= 4
