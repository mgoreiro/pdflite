# PDF Lite - aligera PDFs.
# Copyright (C) 2026 Miguel González Oreiro
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Ajustes del usuario guardados en un JSON en su carpeta de configuración."""
from __future__ import annotations

import json
import os
import sys

DEFAULTS = {
    "lang": "",            # "" = automático (idioma del sistema)
    "theme": "auto",       # auto | light | dark
    "preset": "medium",    # low | medium | high | extreme | target
    "target_mb": 10.0,
    "outdir": "",
    "strip_meta": False,
    "replace": False,
    "profiles": {},        # nombre -> {preset, target_mb, strip_meta, replace, outdir}
}


def config_dir() -> str:
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, "PDFLite")
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/PDFLite")
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "pdflite")


def _path(path: str | None) -> str:
    return path or os.path.join(config_dir(), "settings.json")


def load(path: str | None = None) -> dict:
    data = dict(DEFAULTS)
    try:
        with open(_path(path), encoding="utf-8") as f:
            stored = json.load(f)
        for k, v in stored.items():
            if k in DEFAULTS and isinstance(v, type(DEFAULTS[k])):
                data[k] = v
    except (OSError, ValueError):
        pass
    return data


def save(data: dict, path: str | None = None) -> None:
    p = _path(path)
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump({k: data[k] for k in DEFAULTS if k in data}, f, indent=2, ensure_ascii=False)
    except OSError:
        pass  # no poder guardar ajustes no debe romper la aplicación
