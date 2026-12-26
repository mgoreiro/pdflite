# PDF Lite - aligera PDFs.
# Copyright (C) 2026 Miguel González Oreiro
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Ejecuta las compresiones en procesos independientes, varias a la vez.

Ventajas frente a un hilo: se aprovechan varios núcleos, se puede cancelar al instante
(se mata el proceso) y un PDF corrupto que cuelgue o rompa MuPDF no arrastra la aplicación.
"""
from __future__ import annotations

import multiprocessing as mp
import multiprocessing.connection as mpc
import os
import threading
from dataclasses import dataclass
from typing import Callable

import compressor

# "spawn" en todos los sistemas: hacer fork con Tk cargado no es seguro.
_CTX = mp.get_context("spawn")


@dataclass
class Job:
    src: str
    dst: str
    preset: str = "medium"
    password: str | None = None
    strip_meta: bool = False
    target_bytes: int | None = None
    replace: bool = False          # sustituir el original (con copia _original)


def default_workers() -> int:
    """Un proceso por núcleo menos uno, entre 1 y 4 (MuPDF consume bastante memoria)."""
    return max(1, min(4, (os.cpu_count() or 2) - 1))


def _child(conn, job: Job) -> None:
    """Código del proceso hijo: aligera y envía el resultado por la tubería."""
    try:
        def prog(f: float) -> None:
            conn.send(("prog", f))
        res = compressor.compress(job.src, job.dst, job.preset, password=job.password,
                                  strip_meta=job.strip_meta, target_bytes=job.target_bytes,
                                  progress=prog)
        conn.send(("ok", res))
    except compressor.PasswordError:
        conn.send(("pw", ""))
    except BaseException as e:  # noqa: BLE001
        conn.send(("err", f"{type(e).__name__}: {e}"))
    finally:
        conn.close()


def _remove(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


def run_jobs(jobs: list[Job], on_event: Callable[[str, Job, object], None],
             cancel: threading.Event, workers: int | None = None) -> None:
    """Procesa `jobs` con hasta `workers` procesos a la vez.

    `on_event(kind, job, data)` se llama desde el hilo que invoca a run_jobs con:
    "start" (None), "prog" (fracción 0..1), "ok" (Result), "pw" (None), "err" (texto),
    "cancelled" (None, para un archivo que estaba en curso).
    Al cancelar se mata a los procesos en marcha y se borran sus salidas parciales.
    """
    workers = workers or default_workers()
    pending = list(jobs)
    running: dict = {}                       # conexión -> (proceso, job)

    def stop_all() -> None:
        for conn, (proc, job) in list(running.items()):
            proc.terminate()
            proc.join(5)
            conn.close()
            _remove(job.dst)
            on_event("cancelled", job, None)
        running.clear()

    while pending or running:
        if cancel.is_set():
            stop_all()
            return
        while pending and len(running) < workers:
            job = pending.pop(0)
            parent, child = _CTX.Pipe(duplex=False)
            proc = _CTX.Process(target=_child, args=(child, job), daemon=True)
            proc.start()
            child.close()                     # el padre solo lee; así se detecta el fin del hijo
            running[parent] = (proc, job)
            on_event("start", job, None)
        for conn in mpc.wait(list(running), timeout=0.1):
            proc, job = running[conn]
            try:
                kind, data = conn.recv()
            except (EOFError, OSError):       # el hijo murió sin avisar
                kind, data = "err", "El proceso terminó inesperadamente"
            if kind == "prog":
                on_event("prog", job, data)
                continue
            proc.join(5)
            conn.close()
            del running[conn]
            if kind == "ok":
                try:
                    if job.replace:
                        if data.size_after < data.size_before:
                            compressor.replace_original(job.src, job.dst)
                        else:
                            _remove(job.dst)
                except OSError as e:
                    on_event("err", job, f"{type(e).__name__}: {e}")
                    continue
            elif kind in ("pw", "err"):
                _remove(job.dst)
            on_event(kind, job, data)
