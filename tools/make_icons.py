# PDF Lite - generador de iconos.
# Copyright (C) 2026 Miguel González Oreiro <mgoreiro@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Genera assets/icon.png, icon.ico, icon.icns y una hoja de vista previa.

Uso:  python tools/make_icons.py        (requiere Pillow)
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
S = 2048  # lienzo de trabajo (se reduce a 1024)
K = S / 1024  # factor de escala respecto al diseño 1024

TOP, BOTTOM = (232, 80, 84), (170, 30, 40)  # degradado rojo
RED = (190, 36, 44)


def sc(v):
    return int(round(v * K))


def font(size):
    for p in (r"C:\Windows\Fonts\arialbd.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, sc(size))
    return ImageFont.load_default()


def render() -> Image.Image:
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    # Fondo: cuadrado redondeado con degradado vertical.
    grad = Image.new("RGBA", (S, S))
    gd = ImageDraw.Draw(grad)
    for y in range(S):
        t = y / (S - 1)
        gd.line([(0, y), (S, y)], fill=tuple(int(TOP[i] + (BOTTOM[i] - TOP[i]) * t) for i in range(3)) + (255,))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([sc(48), sc(48), sc(976), sc(976)], radius=sc(210), fill=255)
    img.paste(grad, (0, 0), mask)

    d = ImageDraw.Draw(img)

    # Sombra suave del documento.
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon(
        [(sc(280), sc(206)), (sc(624), sc(206)), (sc(744), sc(326)), (sc(744), sc(850)), (sc(280), sc(850))],
        fill=(0, 0, 0, 70))
    from PIL import ImageFilter
    sh = sh.filter(ImageFilter.GaussianBlur(sc(14)))
    img.alpha_composite(sh)
    d = ImageDraw.Draw(img)

    # Documento con esquina doblada.
    d.polygon([(sc(280), sc(190)), (sc(624), sc(190)), (sc(744), sc(310)), (sc(744), sc(834)), (sc(280), sc(834))],
              fill=(255, 255, 255, 255))
    d.polygon([(sc(624), sc(190)), (sc(624), sc(310)), (sc(744), sc(310))], fill=(236, 205, 207, 255))

    # Símbolo de compresión: dos flechas que convergen hacia una línea central.
    w = sc(30)
    cx = sc(512)
    d.line([(cx, sc(330)), (cx, sc(430))], fill=RED, width=w)
    d.polygon([(cx - sc(62), sc(410)), (cx + sc(62), sc(410)), (cx, sc(490))], fill=RED)
    d.line([(cx, sc(690)), (cx, sc(590))], fill=RED, width=w)
    d.polygon([(cx - sc(62), sc(610)), (cx + sc(62), sc(610)), (cx, sc(530))], fill=RED)
    d.rounded_rectangle([sc(360), sc(502), sc(664), sc(518)], radius=sc(8), fill=RED)

    # Etiqueta PDF.
    f = font(120)
    tw = d.textlength("PDF", font=f)
    d.text(((S - tw) / 2, sc(704)), "PDF", font=f, fill=RED)

    return img.resize((1024, 1024), Image.LANCZOS)


def main():
    os.makedirs(OUT, exist_ok=True)
    big = render()
    big.save(os.path.join(OUT, "icon.png"))
    big.save(os.path.join(OUT, "icon.ico"),
             sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    try:
        big.save(os.path.join(OUT, "icon.icns"))
    except Exception as e:  # noqa: BLE001
        print("ICNS no generado:", e, file=sys.stderr)

    # Hoja de vista previa (no se sube al repositorio).
    sizes = [256, 128, 64, 48, 32, 16]
    sheet = Image.new("RGB", (1100, 640), (255, 255, 255))
    dark = Image.new("RGB", (1100, 320), (32, 33, 36))
    sheet.paste(dark, (0, 320))
    for row, bg in enumerate(((255, 255, 255), (32, 33, 36))):
        x = 30
        for s in sizes:
            ic = big.resize((s, s), Image.LANCZOS)
            sheet.paste(ic, (x, 30 + row * 320 + (256 - s) // 2), ic)
            x += s + 40
    sheet.save(os.path.join(OUT, "preview.png"))
    print("OK:", sorted(os.listdir(OUT)))


if __name__ == "__main__":
    main()
