# PDF Lite - aligera PDFs.
# Copyright (C) 2026 Miguel González Oreiro <mgoreiro@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Motor de compresión de PDFs (sin dependencias externas además de PyMuPDF)."""
from __future__ import annotations

import os
from dataclasses import dataclass

import pymupdf as fitz  # PyMuPDF

# nivel -> (dpi_umbral, dpi_objetivo, calidad JPEG, escala de grises)
PRESETS = {
    "Baja (mejor calidad)": (200, 150, 85, False),
    "Media (recomendada)": (150, 110, 70, False),
    "Alta (archivo mínimo)": (110, 72, 50, False),
    "Extrema (escala de grises)": (90, 60, 35, True),
}


@dataclass
class Result:
    src: str
    dst: str
    size_before: int
    size_after: int

    @property
    def saved_pct(self) -> float:
        if not self.size_before:
            return 0.0
        return (1 - self.size_after / self.size_before) * 100


def compress(src: str, dst: str, preset: str = "Media (recomendada)") -> Result:
    threshold, target, quality, gray = PRESETS[preset]
    before = os.path.getsize(src)
    doc = fitz.open(src)
    try:
        if doc.needs_pass:
            raise ValueError("El PDF está protegido con contraseña.")
        doc.rewrite_images(
            dpi_threshold=threshold,
            dpi_target=target,
            quality=quality,
            lossy=True,
            lossless=True,
            set_to_gray=gray,
        )
        doc.save(dst, garbage=4, deflate=True, deflate_images=True,
                 deflate_fonts=True, clean=True, use_objstms=True)
    finally:
        doc.close()
    after = os.path.getsize(dst)
    # Si no se logró reducir, conserva el original.
    if after >= before:
        with open(src, "rb") as f, open(dst, "wb") as g:
            g.write(f.read())
        after = before
    return Result(src, dst, before, after)


def default_output(path: str) -> str:
    base, ext = os.path.splitext(path)
    return f"{base}_ligero{ext}"
