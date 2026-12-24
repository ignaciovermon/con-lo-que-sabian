"""Piezas básicas del dibujo animado: figuras con contorno grueso, degradados y texto."""
import math
import random
from functools import lru_cache

import numpy as np
import skia

from . import datos

W, H = 1080, 1920
LINEA = 0xFF17130F
AMARILLO, BLANCO, ROJO, NARANJO, AZUL = 0xFFD23F, 0xFFFFFF, 0xC8302B, 0xE08A1E, 0x2F7FA8


def lienzo(w=W, h=H):
    return skia.Surface.MakeRaster(skia.ImageInfo.Make(w, h, skia.kRGBA_8888_ColorType, skia.kPremul_AlphaType))


def pixeles(superficie, destino=None):
    w, h = superficie.width(), superficie.height()
    destino = np.empty((h, w, 4), np.uint8) if destino is None else destino
    superficie.readPixels(superficie.imageInfo(), destino, w * 4)
    return destino


def rgb(h, a=255):
    return skia.Color(h >> 16 & 255, h >> 8 & 255, h & 255, a)


def mezcla(a, b, k):
    return sum(int((a >> s & 255) * (1 - k) + (b >> s & 255) * k) << s for s in (16, 8, 0))


def oscuro(c, k=.22):
    return mezcla(c, 0x0A0A14, k)


def claro(c, k=.2):
    return mezcla(c, 0xFFFFFF, k)


def camino(puntos, cerrado=True, curvo=False):
    p = skia.Path()
    if curvo and cerrado:
        m = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(puntos, puntos[1:] + puntos[:1])]
        p.moveTo(*m[-1])
        for q, n in zip(puntos, m):
            p.quadTo(*q, *n)
    elif curvo:
        p.moveTo(*puntos[0])
        for a, b in zip(puntos[1:-1], puntos[2:]):
            f = (b if b is puntos[-1] else ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
            p.quadTo(*a, *f)
    else:
        p.moveTo(*puntos[0])
        for q in puntos[1:]:
            p.lineTo(*q)
    if cerrado:
        p.close()
    return p


def relleno(c, p, color, a=255):
    c.drawPath(p, skia.Paint(AntiAlias=True, Color=rgb(color, a)))


def trazo(c, p, ancho=8, color=LINEA, a=255):
    c.drawPath(p, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=ancho, StrokeCap=skia.Paint.kRound_Cap,
                             StrokeJoin=skia.Paint.kRound_Join, Color=skia.Color(color >> 16 & 255, color >> 8 & 255, color & 255, a)))


def forma(c, p, color, ancho=8, sombra=None):
    """Relleno, sombra recortada a la forma y contorno."""
    relleno(c, p, color)
    if sombra:
        c.save()
        c.clipPath(p, skia.ClipOp.kIntersect, True)
        relleno(c, sombra, oscuro(color, .3))
        c.restore()
    if ancho:
        trazo(c, p, ancho)


def poli(c, puntos, color, ancho=8, curvo=False, sombra=None):
    forma(c, camino(puntos, curvo=curvo), color, ancho, sombra)


def circulo(x, y, r, ry=None):
    p = skia.Path()
    p.addOval(skia.Rect.MakeLTRB(x - r, y - (ry or r), x + r, y + (ry or r)))
    return p


def caja(x, y, w, h, r=0):
    p = skia.Path()
    p.addRoundRect(skia.Rect.MakeXYWH(x, y, w, h), r, r)
    return p


def linea(c, puntos, ancho=6, color=LINEA, curvo=False, a=255):
    trazo(c, camino(puntos, False, curvo), ancho, color, a)


def degradado(c, arriba, abajo, y0=0, y1=H, x0=-600, x1=W + 600):
    s = skia.GradientShader.MakeLinear([skia.Point(0, y0), skia.Point(0, y1)], [rgb(arriba), rgb(abajo)])
    c.drawRect(skia.Rect.MakeLTRB(x0, y0, x1, y1), skia.Paint(Shader=s))


def resplandor(c, x, y, r, color, a=160):
    s = skia.GradientShader.MakeRadial(skia.Point(x, y), r, [rgb(color, a), rgb(color, 0)])
    c.drawCircle(x, y, r, skia.Paint(Shader=s, AntiAlias=True))


def elipse(c, x, y, r, color, ancho=8, ry=None, sombra=None):
    forma(c, circulo(x, y, r, ry), color, ancho, sombra)


def bloque(c, x, y, w, h, color, ancho=8, r=0, sombra=None):
    forma(c, caja(x, y, w, h, r), color, ancho, sombra)


class en:
    """Bloque `with` que mueve, gira y escala el lápiz, y lo devuelve a su lugar al salir."""

    def __init__(self, c, x=0., y=0., s=1., giro=0., sx=None):
        self.c, self.a = c, (x, y, s, giro, sx)

    def __enter__(self):
        x, y, s, giro, sx = self.a
        self.c.save()
        self.c.translate(x, y)
        self.c.rotate(giro)
        self.c.scale(s if sx is None else sx, s)

    def __exit__(self, *_):
        self.c.restore()


# ---------- Movimiento ----------

def suave(k):
    k = max(0., min(1., k))
    return k * k * (3 - 2 * k)


def salto(k):
    """Entrada con rebote, de 0 a 1."""
    k = max(0., min(1., k))
    return 1 + 2.7 * (k - 1) ** 3 + 1.7 * (k - 1) ** 2 if k > 0 else 0.


# ---------- Texto ----------

@lru_cache(1)
def _letra():
    return skia.Typeface.MakeFromFile(str(datos.RAIZ / "fuentes/LilitaOne-Regular.ttf"))


def fuente(tam):
    return skia.Font(_letra(), tam)


def ancho_texto(s, tam):
    return fuente(tam).measureText(s)


def texto(c, s, x, y, tam, color=0xFFFFFF, borde=14, giro=0., escala=1.):
    f = fuente(tam)
    w = f.measureText(s)
    c.save()
    c.translate(x, y)
    c.rotate(giro)
    c.scale(escala, escala)
    if borde:
        p = skia.Paint(AntiAlias=True, Color=LINEA, Style=skia.Paint.kStrokeAndFill_Style, StrokeWidth=borde, StrokeJoin=skia.Paint.kRound_Join)
        c.drawString(s, -w / 2, tam * .35 + 5, f, p)
    c.drawString(s, -w / 2, tam * .35, f, skia.Paint(AntiAlias=True, Color=rgb(color)))
    c.restore()
    return w


def etiqueta(c, s, x, y, tam, color=0xC8302B, giro=-3., escala=1.):
    w = fuente(tam).measureText(s)
    c.save()
    c.translate(x, y)
    c.rotate(giro)
    c.scale(escala, escala)
    relleno(c, caja(-w / 2 - 34, -tam * .68 + 10, w + 68, tam * 1.36, 12), 0x000000, 110)
    forma(c, caja(-w / 2 - 34, -tam * .68, w + 68, tam * 1.36, 12), color, 7)
    c.drawString(s, -w / 2, tam * .35, fuente(tam), skia.Paint(AntiAlias=True, Color=rgb(0xFFFFFF)))
    c.restore()


