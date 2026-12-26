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

Progress = Callable[[float], None]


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


def _render(src: str, dst: str, preset: str, password: str | None, strip_meta: bool,
            progress: Progress | None = None) -> int:
    """Aligera con un nivel y devuelve el tamaño. `progress` recibe 0..1 por etapas."""
    def rep(f: float) -> None:
        if progress:
            progress(f)

    threshold, target, quality, gray = PRESETS[preset]
    doc = fitz.open(src)
    try:
        if doc.needs_pass and not (password and doc.authenticate(password)):
            raise PasswordError("password")
        rep(0.05)
        doc.rewrite_images(dpi_threshold=threshold, dpi_target=target, quality=quality,
                           lossy=True, lossless=True, set_to_gray=gray)
        rep(0.8)
        if strip_meta:
            doc.set_metadata({})
            doc.del_xml_metadata()
        doc.save(dst, garbage=4, deflate=True, deflate_images=True,
                 deflate_fonts=True, clean=True, use_objstms=True)
    finally:
        doc.close()
    rep(1.0)
    return os.path.getsize(dst)


def _keep_original(src: str, dst: str) -> None:
    shutil.copyfile(src, dst)


def compress(src: str, dst: str, preset: str = "medium", *, password: str | None = None,
             strip_meta: bool = False, target_bytes: int | None = None,
             cancel: Callable[[], bool] | None = None, progress: Progress | None = None) -> Result:
    """Aligera `src` y lo guarda en `dst`. Si no se consigue reducir, `dst` es copia del original.

    Con preset == "target" prueba los niveles de menos a más agresivo hasta no superar
    `target_bytes`; si ni el más agresivo lo logra, se queda con el más pequeño.
    `progress` recibe una fracción 0..1 (creciente) del avance de este archivo.
    """
    before = os.path.getsize(src)
    if preset == TARGET:
        if not target_bytes:
            raise ValueError("target_bytes requerido")
        if before <= target_bytes and not strip_meta:
            _keep_original(src, dst)
            if progress:
                progress(1.0)
            return Result(src, dst, before, before, "", True)
        used, after = "", before
        for i, level in enumerate(ORDER):
            if cancel and cancel():
                raise Cancelled()
            sub = (lambda f, i=i: progress((i + f) / len(ORDER))) if progress else None
            after = _render(src, dst, level, password, strip_meta, sub)
            used = level
            if after <= target_bytes:
                break
        met = after <= target_bytes
    else:
        after = _render(src, dst, preset, password, strip_meta, progress)
        used, met = preset, None
    if after >= before and not strip_meta:
        _keep_original(src, dst)
        after = before
    if progress:
        progress(1.0)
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


def analyze(src: str, password: str | None = None, sample: int = 5) -> str:
    """Clasifica el contenido mirando unas pocas páginas: "scan" (páginas que son una imagen
    sin texto, típico de escáneres), "text" (casi sin imágenes) o "mixed"."""
    doc = fitz.open(src)
    try:
        if doc.needs_pass and not (password and doc.authenticate(password)):
            return "mixed"
        n = min(doc.page_count, sample)
        if n == 0:
            return "text"
        scans = images = 0
        for i in range(n):
            page = doc[i]
            area = abs(page.rect) or 1.0
            cover = 0.0
            for info in page.get_image_info():
                cover += abs(fitz.Rect(info["bbox"]) & page.rect)
            cover = min(cover / area, 1.0)
            has_text = len(page.get_text("text").strip()) >= 30
            if cover > 0.7 and not has_text:
                scans += 1
            if cover > 0.15:
                images += 1
        if scans == n:
            return "scan"
        if images == 0:
            return "text"
        return "mixed"
    finally:
        doc.close()


def preview(src: str, preset: str, page: int = 0, password: str | None = None,
            width: int = 520) -> dict:
    """Renderiza una página antes y después de aligerarla con `preset`.

    Devuelve PNG (bytes) de ambas versiones, el tamaño de esa página sola con cada versión
    y el número total de páginas."""
    doc = fitz.open(src)
    tmp = tempfile.mkdtemp(prefix="pdflite_prev_")
    try:
        if doc.needs_pass and not (password and doc.authenticate(password)):
            raise PasswordError("password")
        total = doc.page_count
        page = min(max(page, 0), total - 1)
        single = fitz.open()
        single.insert_pdf(doc, from_page=page, to_page=page)
        p0, p1 = os.path.join(tmp, "orig.pdf"), os.path.join(tmp, "new.pdf")
        single.save(p0, garbage=4, deflate=True)
        single.close()
        size0 = os.path.getsize(p0)
        size1 = _render(p0, p1, preset, None, False)
        pngs = []
        for path in (p0, p1):
            d = fitz.open(path)
            try:
                pg = d[0]
                z = width / pg.rect.width
                pngs.append(pg.get_pixmap(matrix=fitz.Matrix(z, z)).tobytes("png"))
            finally:
                d.close()
        return {"orig_png": pngs[0], "new_png": pngs[1], "orig_size": size0,
                "new_size": min(size1, size0), "pages": total, "page": page}
    finally:
        doc.close()
        shutil.rmtree(tmp, ignore_errors=True)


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
