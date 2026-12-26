# PDF Lite - comprobación de actualizaciones.
# Copyright (C) 2026 Miguel González Oreiro
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Consulta la última release publicada en GitHub (solo lectura, sin enviar datos
del usuario) y, en Windows, permite descargar, verificar y lanzar el instalador."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass

REPO = "mgoreiro/pdflite"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
INSTALLER_ASSET = "PDFLite-setup-x64.exe"
SUMS_ASSET = "SHA256SUMS"
TIMEOUT = 8
UA = {"User-Agent": "PDFLite-update-check"}
log = logging.getLogger("pdflite")


@dataclass
class UpdateInfo:
    version: str
    notes: str
    page_url: str
    installer_url: str | None   # instalador de Windows, si la release lo incluye
    sums_url: str | None = None  # SHA256SUMS de la release


class ChecksumError(ValueError):
    """La descarga no coincide con la suma SHA-256 publicada."""


# --- red -------------------------------------------------------------------------------------
def ssl_context() -> ssl.SSLContext:
    """Contexto TLS con verificación completa. Activa VERIFY_X509_PARTIAL_CHAIN, que Python 3.13+
    trae por defecto y 3.12 no: admite como ancla un intermedio presente en el almacén del
    sistema, necesario cuando el servidor no envía la cadena completa (p. ej. certificados
    recientes de Let's Encrypt)."""
    ctx = ssl.create_default_context()
    ctx.verify_flags |= getattr(ssl, "VERIFY_X509_PARTIAL_CHAIN", 0)
    return ctx


def _is_cert_error(exc: BaseException) -> bool:
    return isinstance(getattr(exc, "reason", exc), ssl.SSLError)


def _curl_get(url: str, dst: str, headers: dict, timeout: int) -> None:
    """Descarga con el curl del sistema (en Windows usa Schannel y el almacén de certificados
    del sistema, que completa cadenas incompletas). Mantiene la verificación TLS y solo HTTPS."""
    exe = shutil.which("curl")
    if not exe:
        raise OSError("curl no disponible")
    cmd = [exe, "-fsSL", "--proto", "=https", "--proto-redir", "=https", "--max-time", str(timeout),
           "-o", dst]
    for k, v in headers.items():
        cmd += ["-H", f"{k}: {v}"]
    subprocess.run(cmd + [url], check=True, timeout=timeout + 15,  # noqa: S603
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def fetch(url: str, dst: str, timeout: int = TIMEOUT, headers: dict | None = None,
          limit: int | None = None) -> None:
    """Descarga `url` a `dst`. Ante un fallo de certificado reintenta con curl del sistema;
    cualquier otro error se propaga. `limit` (bytes) acota el tamaño aceptado."""
    headers = {**UA, **(headers or {})}
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout, context=ssl_context()) as r, \
                open(dst, "wb") as f:
            total = 0
            while chunk := r.read(1 << 16):
                total += len(chunk)
                if limit and total > limit:
                    raise ValueError("respuesta demasiado grande")
                f.write(chunk)
    except (urllib.error.URLError, ssl.SSLError) as e:
        if not _is_cert_error(e):
            raise
        log.warning("Fallo de certificado TLS (%s); reintento con el curl del sistema", e)
        _curl_get(url, dst, headers, max(timeout, 30))


# --- versiones -------------------------------------------------------------------------------
def parse_version(text: str) -> tuple[int, ...]:
    """'v1.2.3' -> (1, 2, 3). Devuelve () si no se puede interpretar."""
    nums = re.findall(r"\d+", text.split("-")[0])
    return tuple(int(n) for n in nums)


def check_latest(current: str) -> UpdateInfo | None:
    """Devuelve información si hay una versión más nueva; None si no, o ante cualquier error."""
    tmp = tempfile.mkdtemp(prefix="pdflite_chk_")
    try:
        path = os.path.join(tmp, "latest.json")
        fetch(API_URL, path, headers={"Accept": "application/vnd.github+json"}, limit=1 << 20)
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if data.get("draft") or data.get("prerelease"):
            return None
        tag = data.get("tag_name", "")
        latest, cur = parse_version(tag), parse_version(current)
        if not latest or not cur or latest <= cur:
            return None
        assets = {a.get("name"): a.get("browser_download_url") for a in data.get("assets", [])}
        return UpdateInfo(tag.lstrip("v"), data.get("body") or "", data.get("html_url", ""),
                          assets.get(INSTALLER_ASSET), assets.get(SUMS_ASSET))
    except Exception as e:  # noqa: BLE001 - sin red o API caída: no molestar al usuario
        log.info("Comprobación de actualizaciones sin resultado: %s", e)
        return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def can_self_update(info: UpdateInfo | None = None) -> bool:
    """La instalación automática solo se ofrece en Windows con el ejecutable empaquetado y,
    si se pasa `info`, únicamente cuando la release publica el instalador *y* sus sumas."""
    ok = sys.platform == "win32" and getattr(sys, "frozen", False)
    if info is not None:
        ok = ok and bool(info.installer_url and info.sums_url)
    return ok


# --- verificación ----------------------------------------------------------------------------
def parse_sums(text: str, name: str) -> str | None:
    """Busca el hash de `name` en un SHA256SUMS («<hex>  <archivo>» o «<hex> *<archivo>»)."""
    for line in text.splitlines():
        m = re.fullmatch(r"([0-9a-fA-F]{64})\s+\*?(.+?)\s*", line)
        if m and os.path.basename(m.group(2)) == name:
            return m.group(1).lower()
    return None


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def verify_file(path: str, expected: str) -> None:
    got = sha256_file(path)
    if got != expected.lower():
        raise ChecksumError(f"SHA-256 no coincide (esperado {expected[:12]}…, obtenido {got[:12]}…)")


def _check_url(url: str) -> None:
    if not url.startswith("https://github.com/"):
        raise ValueError("URL de descarga no válida")


def download_installer(url: str, sums_url: str) -> str:
    """Descarga el instalador y verifica su SHA-256 contra el SHA256SUMS de la release.
    Si no coincide, borra el archivo y lanza ChecksumError. Devuelve la ruta."""
    _check_url(url)
    _check_url(sums_url)
    tmp = tempfile.mkdtemp(prefix="pdflite_upd_")
    sums_path = os.path.join(tmp, SUMS_ASSET)
    fetch(sums_url, sums_path, limit=1 << 20)
    with open(sums_path, encoding="utf-8", errors="replace") as f:
        expected = parse_sums(f.read(), INSTALLER_ASSET)
    os.remove(sums_path)
    if not expected:
        raise ChecksumError("la release no publica la suma del instalador")
    dst = os.path.join(tmp, INSTALLER_ASSET)
    fetch(url, dst, timeout=60)
    try:
        verify_file(dst, expected)
    except ChecksumError:
        os.remove(dst)
        raise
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
