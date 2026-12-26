# PDF Lite - aligera PDFs.
# Copyright (C) 2026 Miguel González Oreiro
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Motor de compresión de PDFs (sin dependencias externas además de PyMuPDF)."""
from __future__ import annotations

import os
import shutil
import tempfile
from dataclasses import dataclass
from typing import Callable

import pymupdf as fitz  # PyMuPDF

# id de nivel -> (dpi_umbral, dpi_objetivo, calidad JPEG, escala de grises)
PRESETS = {
    "low": (200, 150, 85, False),
    "medium": (150, 110, 70, False),
    "high": (110, 72, 50, False),
    "extreme": (90, 60, 35, True),
}
ORDER = list(PRESETS)          # de menos a más agresivo
TARGET = "target"              # modo especial: «que pese menos de N MB»


class PasswordError(ValueError):
    """El PDF está protegido y falta la contraseña o es incorrecta."""


class Cancelled(Exception):
    """El usuario canceló la operación."""


@dataclass
class Result:
    src: str
    dst: str
    size_before: int
    size_after: int
    preset_used: str = ""
    target_met: bool | None = None   # solo en modo objetivo

    @property
    def saved_pct(self) -> float:
        if not self.size_before:
            return 0.0
        return (1 - self.size_after / self.size_before) * 100


def needs_password(src: str) -> bool:
    doc = fitz.open(src)
    try:
        return bool(doc.needs_pass)
    finally:
        doc.close()


def check_password(src: str, password: str) -> bool:
    doc = fitz.open(src)
    try:
        return bool(doc.authenticate(password))
    finally:
        doc.close()


def _render(src: str, dst: str, preset: str, password: str | None, strip_meta: bool) -> int:
    threshold, target, quality, gray = PRESETS[preset]
    doc = fitz.open(src)
    try:
        if doc.needs_pass and not (password and doc.authenticate(password)):
            raise PasswordError("password")
        doc.rewrite_images(dpi_threshold=threshold, dpi_target=target, quality=quality,
                           lossy=True, lossless=True, set_to_gray=gray)
        if strip_meta:
            doc.set_metadata({})
            doc.del_xml_metadata()
        doc.save(dst, garbage=4, deflate=True, deflate_images=True,
                 deflate_fonts=True, clean=True, use_objstms=True)
    finally:
        doc.close()
    return os.path.getsize(dst)


def _keep_original(src: str, dst: str) -> None:
    shutil.copyfile(src, dst)


def compress(src: str, dst: str, preset: str = "medium", *, password: str | None = None,
             strip_meta: bool = False, target_bytes: int | None = None,
             cancel: Callable[[], bool] | None = None) -> Result:
    """Aligera `src` y lo guarda en `dst`. Si no se consigue reducir, `dst` es copia del original.

    Con preset == "target" prueba los niveles de menos a más agresivo hasta no superar
    `target_bytes`; si ni el más agresivo lo logra, se queda con el más pequeño.
    """
    before = os.path.getsize(src)
    if preset == TARGET:
        if not target_bytes:
            raise ValueError("target_bytes requerido")
        if before <= target_bytes and not strip_meta:
            _keep_original(src, dst)
            return Result(src, dst, before, before, "", True)
        used, after = "", before
        for level in ORDER:
            if cancel and cancel():
                raise Cancelled()
            after = _render(src, dst, level, password, strip_meta)
            used = level
            if after <= target_bytes:
                break
        met = after <= target_bytes
    else:
        after = _render(src, dst, preset, password, strip_meta)
        used, met = preset, None
    if after >= before and not strip_meta:
        _keep_original(src, dst)
        after = before
    return Result(src, dst, before, after, used, met)


def estimate(src: str, password: str | None = None, strip_meta: bool = False,
             cancel: Callable[[], bool] | None = None) -> dict[str, int]:
    """Tamaño resultante con cada nivel (usa archivos temporales)."""
    sizes: dict[str, int] = {}
    tmp = tempfile.mkdtemp(prefix="pdflite_est_")
    try:
        for level in ORDER:
            if cancel and cancel():
                raise Cancelled()
            sizes[level] = _render(src, os.path.join(tmp, level + ".pdf"), level, password, strip_meta)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return sizes


def default_output(path: str) -> str:
    base, ext = os.path.splitext(path)
    return f"{base}_ligero{ext}"


def replace_original(src: str, compressed: str) -> str:
    """Sustituye `src` por el PDF aligerado y guarda el original como `nombre_original.pdf`.
    Devuelve la ruta de la copia de seguridad."""
    base, ext = os.path.splitext(src)
    backup, n = f"{base}_original{ext}", 2
    while os.path.exists(backup):
        backup = f"{base}_original{n}{ext}"
        n += 1
    os.replace(src, backup)
    os.replace(compressed, src)
    return backup
