# PDF Lite - comprobación de actualizaciones.
# Copyright (C) 2026 Miguel González Oreiro
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Consulta la última release publicada en GitHub (solo lectura, sin enviar datos
del usuario) y, en Windows, permite descargar y lanzar el instalador."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from dataclasses import dataclass

REPO = "mgoreiro/pdflite"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
INSTALLER_ASSET = "PDFLite-setup-x64.exe"
TIMEOUT = 8
UA = {"User-Agent": "PDFLite-update-check"}


@dataclass
class UpdateInfo:
    version: str
    notes: str
    page_url: str
    installer_url: str | None  # solo si la release incluye el instalador de Windows


def parse_version(text: str) -> tuple[int, ...]:
    """'v1.2.3' -> (1, 2, 3). Devuelve () si no se puede interpretar."""
    nums = re.findall(r"\d+", text.split("-")[0])
    return tuple(int(n) for n in nums)


def check_latest(current: str) -> UpdateInfo | None:
    """Devuelve información si hay una versión más nueva; None si no, o ante cualquier error."""
    try:
        req = urllib.request.Request(API_URL, headers={"Accept": "application/vnd.github+json", **UA})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            data = json.load(r)
        if data.get("draft") or data.get("prerelease"):
            return None
        tag = data.get("tag_name", "")
        latest, cur = parse_version(tag), parse_version(current)
        if not latest or not cur or latest <= cur:
            return None
        url = next((a["browser_download_url"] for a in data.get("assets", [])
                    if a.get("name") == INSTALLER_ASSET), None)
        return UpdateInfo(tag.lstrip("v"), data.get("body") or "", data.get("html_url", ""), url)
    except Exception:  # noqa: BLE001 - sin red o API caída: no molestar al usuario
        return None


def can_self_update() -> bool:
    """La instalación automática solo se ofrece en Windows con el ejecutable empaquetado."""
    return sys.platform == "win32" and getattr(sys, "frozen", False)


def download_installer(url: str) -> str:
    """Descarga el instalador a una carpeta temporal y devuelve su ruta."""
    if not url.startswith("https://github.com/"):
        raise ValueError("URL de descarga no válida")
    dst = os.path.join(tempfile.mkdtemp(prefix="pdflite_upd_"), INSTALLER_ASSET)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r, open(dst, "wb") as f:
        while chunk := r.read(1 << 16):
            f.write(chunk)
    return dst


def clean_env(environ=None) -> dict:
    """Entorno sin las variables internas de PyInstaller.

    Si un ejecutable «onefile» lanza a otro (el instalador, que a su vez abre la app nueva),
    el hijo hereda esas variables y intenta usar la carpeta temporal _MEI... del padre, que se
    borra al cerrarse éste: «Failed to load Python DLL». Se limpian y se pide un arranque limpio.
    """
    env = {k: v for k, v in (os.environ if environ is None else environ).items()
           if not (k.startswith("_PYI_") or k == "_MEIPASS2")}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return env


def launch_installer(path: str) -> None:
    subprocess.Popen([path], close_fds=True, env=clean_env())  # noqa: S603
