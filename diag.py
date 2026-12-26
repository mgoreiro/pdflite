# PDF Lite - aligera PDFs.
# Copyright (C) 2026 Miguel González Oreiro
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Registro de errores y texto de diagnóstico para reportar problemas."""
from __future__ import annotations

import logging
import logging.handlers
import os
import platform
import sys
import threading

import settings

log = logging.getLogger("pdflite")


def log_path() -> str:
    return os.path.join(settings.config_dir(), "pdflite.log")


def setup() -> None:
    """Archivo de registro rotatorio (256 KB x 3) y captura de excepciones no controladas."""
    if log.handlers:
        return
    log.setLevel(logging.INFO)
    try:
        os.makedirs(settings.config_dir(), exist_ok=True)
        h = logging.handlers.RotatingFileHandler(log_path(), maxBytes=256 * 1024, backupCount=2,
                                                 encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(h)
    except OSError:
        log.addHandler(logging.NullHandler())

    def hook(etype, value, tb):
        log.error("Excepción no controlada", exc_info=(etype, value, tb))
        sys.__excepthook__(etype, value, tb)
    sys.excepthook = hook
    threading.excepthook = lambda a: log.error("Excepción en hilo %s", a.thread, exc_info=(
        a.exc_type, a.exc_value, a.exc_traceback))


def _redact(text: str) -> str:
    """Oculta la carpeta personal del usuario antes de compartir el texto."""
    home = os.path.expanduser("~")
    return text.replace(home, "~") if home and home != "~" else text


def tail(lines: int = 40) -> str:
    try:
        with open(log_path(), encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-lines:])
    except OSError:
        return ""


def info_text(version: str, lang: str, extra: dict | None = None) -> str:
    def ver(mod: str) -> str:
        try:
            return str(getattr(__import__(mod), "__version__", "?"))
        except Exception:  # noqa: BLE001
            return "no disponible"
    rows = {
        "PDF Lite": version,
        "Sistema": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "Python": f"{platform.python_version()}{' (empaquetado)' if getattr(sys, 'frozen', False) else ''}",
        "PyMuPDF": ver("pymupdf"), "tkinterdnd2": ver("tkinterdnd2"),
        "sv-ttk": ver("sv_ttk"), "darkdetect": ver("darkdetect"),
        "Idioma": lang,
    }
    rows.update(extra or {})
    head = "\n".join(f"{k}: {v}" for k, v in rows.items())
    return _redact(f"{head}\n\n--- Últimas líneas del registro ---\n{tail() or '(vacío)'}")
