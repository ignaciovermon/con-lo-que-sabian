"""Rótulos sobre la imagen 3D: letras finas y gruesas, cajas y movimiento."""
from functools import lru_cache

import numpy as np
import skia

from . import datos

W, H = 1080, 1920
NARANJO, ROJO, AZUL, BLANCO, NOCHE = 0xE8762B, 0xE0483A, 0x3F8FE0, 0xFFFFFF, 0x0A0B10


def lienzo(w=W, h=H):
    return skia.Surface.MakeRaster(skia.ImageInfo.Make(w, h, skia.kRGBA_8888_ColorType, skia.kPremul_AlphaType))


def pixeles(superficie, destino=None):
    w, h = superficie.width(), superficie.height()
    destino = np.empty((h, w, 4), np.uint8) if destino is None else destino
    superficie.readPixels(superficie.imageInfo(), destino, w * 4)
    return destino


def rgb(h, a=255):
    return skia.Color(h >> 16 & 255, h >> 8 & 255, h & 255, max(0, min(255, int(a))))


def mezcla(a, b, k):
    return sum(int((a >> s & 255) * (1 - k) + (b >> s & 255) * k) << s for s in (16, 8, 0))


def oscuro(c, k=.22):
    return mezcla(c, 0x0A0A14, k)


def claro(c, k=.2):
    return mezcla(c, 0xFFFFFF, k)


def caja(c, x, y, w, h, r, color, a=255, borde=0):
    """Rectángulo redondo, lleno o solo el borde."""
    p = skia.Paint(AntiAlias=True, Color=rgb(color, a))
    if borde:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(borde)
    c.drawRoundRect(skia.Rect.MakeXYWH(x, y, w, h), r, r, p)


class en:
    """Bloque `with` que mueve y escala el lápiz, y lo devuelve a su lugar al salir."""

    def __init__(self, c, x=0., y=0., s=1.):
        self.c, self.a = c, (x, y, s)

    def __enter__(self):
        x, y, s = self.a
        self.c.save()
        self.c.translate(x, y)
        self.c.scale(s, s)

    def __exit__(self, *_):
        self.c.restore()


def suave(k):
    k = max(0., min(1., k))
    return k * k * (3 - 2 * k)


@lru_cache(2)
def _letra(fina):
    return skia.Typeface.MakeFromFile(str(datos.RAIZ / f"fuentes/Inter_{'300Light' if fina else '800ExtraBold'}.ttf"))


def fuente(tam, fina=False, cursiva=False):
    f = skia.Font(_letra(fina), tam)
    f.setSubpixel(True)
    if cursiva:
        f.setSkewX(-.2)
    return f


def ancho_texto(s, tam, fina=False):
    return fuente(tam, fina).measureText(s)


def texto(c, s, x, y, tam, color=BLANCO, fina=False, a=255, cursiva=False, sombra=True, aire=0.):
    """Texto centrado en (x, y) con una sombra difusa que lo separa del fondo. `aire` separa las letras."""
    f = fuente(tam, fina, cursiva)
    letras = [(s, 0.)]
    w = f.measureText(s)
    if aire:
        letras, w = [], 0.
        for q in s:
            letras.append((q, w))
            w += f.measureText(q) + aire
        w -= aire
    for pinta, dy in (((skia.Paint(AntiAlias=True, Color=rgb(0, a * .75), MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, tam * .11 + 2)), 3),) if sombra else ()) + \
            ((skia.Paint(AntiAlias=True, Color=rgb(color, a)), 0),):
        for q, dx in letras:
            c.drawString(q, x - w / 2 + dx, y + tam * .36 + dy, f, pinta)
    return w
