"""Objetos 3D. Van apoyados en y = 0 y centrados en x, z; los de mano tienen el agarre en el origen."""
import math
from functools import lru_cache
from typing import Callable, NamedTuple

import numpy as np

from .dibujo import claro, oscuro
from .formas import BARNIZ, HOJA, LADRILLO, LUZ, MADERA, MATE, METAL, MURO, NIEVE, TELA, TIERRA, Malla, curva, escalar, girar, mover, ruido

S, C = math.sin, math.cos
FUEGO = (1., .42, .12)


class Objeto(NamedTuple):
    malla: Callable          # sin argumentos; los barcos aceptan `nombre`
    ancho: float             # metros
    alto: float
    capa: str                # agua, suelo, mano o icono
    mueve: Callable | None = None   # t -> matriz
    luces: tuple = ()        # ((x, y, z), color, alcance)
    fuego: tuple = ()        # ((x, y, z), tamaño)
    humo: tuple = ()         # ((x, y, z), tamaño)
    giro: float = 0.         # grados, para mostrar su mejor lado


OBJETOS: dict[str, Objeto] = {}


def objeto(nombre, capa, **k):
    def f(g):
        g = lru_cache(4)(g)
        a, b = g().limites()
        OBJETOS[nombre] = Objeto(g, float(b[0] - a[0]), float(b[1]), capa, **k)
        return g
    return f


def _mecer(t):
    return mover(0, .10 * S(t * .9), 0) @ girar(z=1.8 * S(t * .8), x=1.2 * S(t * .6 + 1))


# ---------- Barcos ----------

def _casco(m, largo, manga, alto, tinte, franja=None, popa=.0, mat=MATE):
    """Casco a lo largo de x, con la proa a la derecha. Baja un metro bajo el agua."""
    n, k = 26, 7
    x = np.linspace(-1, 1, n)
    ancho = manga / 2 * np.where(x > 0, np.sqrt(np.maximum(0, 1 - np.abs(x) ** 3.2)), np.sqrt(np.maximum(0, 1 - .45 * np.abs(x) ** 3)))
    cubierta = alto * (1 + .28 * np.maximum(0, x) ** 2 + popa * np.maximum(0, -x - .35))
    p, col = [], []
    v = np.linspace(0, 1, k)
    for lado in (-1, 1):
        q = np.zeros((n, k, 3))
        for j, w in enumerate(v):
            q[:, j, 0] = x * largo / 2 * (1 - .10 * (1 - w) * (x > 0))
            q[:, j, 1] = -1 + (cubierta + 1) * w
            q[:, j, 2] = lado * ancho * (.45 + .55 * w ** .6)
        p.append(q)
    for q in p:
        for j in range(k - 1):
            tinte_j = franja if franja is not None and j == k - 2 else tinte
            a, b, c, d = q[:-1, j], q[1:, j], q[1:, j + 1], q[:-1, j + 1]
            _caras(m, a, b, c, d, tinte_j, mat)
    a, b = p
    _caras(m, a[:-1, -1], a[1:, -1], b[1:, -1], b[:-1, -1], 0x8A6A48, MADERA)
    _caras(m, a[:1, :-1].reshape(-1, 3), a[:1, 1:].reshape(-1, 3), b[:1, 1:].reshape(-1, 3), b[:1, :-1].reshape(-1, 3), oscuro(tinte, .1), mat)
    for q in p:
        m.camino([tuple(z) for z in q[::3, -1]] + [tuple(q[-1, -1])], .05, oscuro(tinte, .3))
    return lambda u: alto * (1 + .28 * max(0, u) ** 2 + popa * max(0, -u - .35))


def _caras(m, a, b, c, d, tinte, mat):
    p = np.stack([a, b, c, d], 1).reshape(-1, 3)
    n = np.repeat(np.cross(b - a, d - a) + 1e-9, 4, 0)
    i = np.arange(len(a))[:, None] * 4
    m._poner(p, n, np.hstack([i, i + 1, i + 2, i, i + 2, i + 3]), tinte, mat, 0.)


def _ventanas(m, xs, y, z, r=.10, brillo=2.2):
    for x in xs:
        for s in (-1, 1):
            m.bola(x, y, s * z, r, r, .03, 0xFFC46B, LUZ, brillo=brillo, n=8)


def _mastil(m, x, y, alto, r=.07):
    m.tubo((x, y - .5, 0), (x, y + alto, 0), r, r * .5, 0x4A3322, MADERA)


def _vela(m, x, y, ancho, alto, tinte=0xD8CBAA, cruz=False):
    """Vela cuadra inflada por el viento, hacia la proa."""
    n = 9
    u, v = np.meshgrid(np.linspace(-1, 1, n), np.linspace(0, 1, n))
    panza = (1 - u ** 2) * np.sin(math.pi * np.clip(v, .02, 1)) ** .7
    p = np.stack([x + .12 + panza * ancho * .28, y + v * alto, u * ancho / 2 * (1.08 - .16 * v)], -1)
    q = lambda a, b: p[a:a + n - 1, b:b + n - 1].reshape(-1, 3)
    _caras(m, q(0, 0), q(0, 1), q(1, 1), q(1, 0), tinte, TELA)
    m.tubo((x + .08, y + alto, -ancho / 2), (x + .08, y + alto, ancho / 2), .05, tinte=0x4A3322, mat=MADERA)
    if cruz:
        for a, b in (((y + alto * .22, 0), (y + alto * .8, 0)), ((y + alto * .55, -ancho * .25), (y + alto * .55, ancho * .25))):
            m.capsula((x + .16 + ancho * .28, *a), (x + .16 + ancho * .28, *b), .09, tinte=0x9A2A22, mat=TELA)


def _jarcia(m, x, y, alto, manga):
    for s in (-1, 1):
        for dx in (-.7, 0, .7):
            m.tubo((x + dx, y, s * manga / 2), (x, y + alto * .85, 0), .014, tinte=0x1C1510, n=4)


def _bandera(m, x, y, z=0., e=1., real=False):
    """Bandera de Chile ondeando hacia -x."""
    k = 12
    for i in range(k):
        a, b = i / k, (i + 1) / k
        f = lambda w: (x - w * 1.8 * e, z + .10 * e * S(w * 9))
        (xa, za), (xb, zb) = f(a), f(b)
        for y0, y1, tinte in ((0, .6, 0xC8202B), (.6, 1.2, 0x1F3F8C if a < .33 else 0xF2F0EA)):
            _caras(m, *[np.array([q]) for q in ((xa, y + y0 * e, za), (xb, y + y0 * e, zb), (xb, y + y1 * e, zb), (xa, y + y1 * e, za))], tinte, TELA)
    for s in (-1, 1):
        pts = [(.17 * e * r * C(math.pi / 2 + j * math.pi / 5), .17 * e * r * S(math.pi / 2 + j * math.pi / 5)) for j, r in enumerate([1, .4] * 5)]
        for j in range(0, 10, 2):
            m.placa([(0, 0), pts[j - 1], pts[j], pts[(j + 1) % 10]], .01, 0xFFFFFF, TELA, mover(x - .3 * e, y + .9 * e, z + .03 * e + s * .05 * e + .08 * e))


@objeto("vapor", "agua", mueve=_mecer, humo=(((-.6, 5.6, 0), 1.6),), giro=-24)
def vapor(nombre=""):
    m = Malla()
    _casco(m, 11, 2.9, 1.5, 0x23262C, 0xB8AE98)
    m.caja(-.6, 1.5, 0, 4.4, 1.1, 1.9, 0xC9BFA6, MADERA).caja(-.6, 2.6, 0, 4.8, .10, 2.2, 0x4A3322, MADERA)
    m.caja(1.2, 2.7, 0, 1.3, 1.0, 1.6, 0x7A5232, MADERA).caja(1.2, 3.7, 0, 1.6, .08, 1.9, 0x2B2320, MADERA)
    m.tubo((-.6, 2.6, 0), (-.6, 5.4, 0), .38, .36, 0xB08A32).tubo((-.6, 4.9, 0), (-.6, 5.45, 0), .39, .39, 0x15161A)
    _ventanas(m, (-2.2, -1.3, .1), 2.1, .96, .13)
    _ventanas(m, (.95, 1.45), 3.25, .81, .14)
    _mastil(m, 3.3, 1.6, 4.4)
    _mastil(m, -3.9, 1.5, 3.8)
    _jarcia(m, 3.3, 1.6, 4.4, 2.2)
    m.capsula((3.3, 5.7, 0), (3.3, 5.9, 0), .10, tinte=0xFFD890, brillo=5.)
    _bandera(m, -5.2, 2.6, 0, .75)
    m.tubo((-5.2, 1.3, 0), (-5.2, 3.6, 0), .035, tinte=0x4A3322)
    return m


@objeto("nao", "agua", mueve=_mecer, giro=-26)
def nao(nombre=""):
    m = Malla()
    _casco(m, 10, 3.3, 1.7, 0x5E3D24, 0x8A5C34, popa=1.5, mat=MADERA)
    m.caja(-3.9, 1.9, 0, 2.0, 1.5, 2.5, 0x6E482A, MADERA).caja(3.3, 1.9, 0, 1.4, .8, 2.0, 0x6E482A, MADERA)
    _ventanas(m, (-4.3, -3.5), 2.7, 1.27, .13)
    for x, a, w in ((2.6, 5.2, 3.0), (-.3, 6.6, 3.8), (-3.4, 4.6, 2.6)):
        _mastil(m, x, 1.8, a, .10)
        _vela(m, x, 3.4 if x > -3 else 4.2, w, a * .42, cruz=x == -.3)
        if x > -3:
            _vela(m, x, 3.5 + a * .46, w * .66, a * .24)
        _jarcia(m, x, 1.8, a, 2.8)
    m.tubo((4.6, 2.4, 0), (6.6, 3.5, 0), .07, .04, 0x4A3322, MADERA)
    m.bola(-4.9, 4.2, 0, .16, .22, .16, 0xFFC46B, brillo=5.)
    return m


@objeto("goleta", "agua", mueve=_mecer, giro=-24)
def goleta(nombre=""):
    m = Malla()
    _casco(m, 11, 2.8, 1.4, 0x2B2A2C, 0xD8D0BC, mat=MADERA)
    m.caja(-2.4, 1.4, 0, 2.6, .8, 1.6, 0x8A6240, MADERA)
    _ventanas(m, (-3.1, -1.8), 1.85, .82, .1)
    for x, a in ((2.4, 6.4), (-1.6, 6.8)):
        _mastil(m, x, 1.5, a, .09)
        for s in (0, 1):
            m.placa([(x - .12, 2.3), (x - 3.1, 2.1), (x - 2.3, 5.2), (x - .12, 6.9)], .05, 0xD8CBAA, TELA, girar(y=6) @ mover(0, 0, -.1)) if not s else None
        _jarcia(m, x, 1.4, a, 2.4)
    m.placa([(6.6, 2.3), (2.7, 6.8), (2.8, 2.3)], .04, 0xCFC09C, TELA)
    m.tubo((4.9, 1.8, 0), (7, 2.6, 0), .07, .04, 0x4A3322, MADERA)
    m.tubo((.5, 1.4, 0), (.5, 3.3, 0), .24, .22, 0x1C1D22)
    _bandera(m, -5.2, 2.4, 0, .75)
    m.tubo((-5.2, 1.3, 0), (-5.2, 3.4, 0), .035, tinte=0x4A3322)
    return m


@objeto("blindado", "agua", mueve=_mecer, humo=(((.1, 6.0, 0), 2.2),), giro=-24)
def blindado(nombre=""):
    m = Malla()
    _casco(m, 14, 3.6, 2.0, 0x2A2C31, 0x3A3D44, mat=METAL)
    m.caja(-.5, 2, 0, 5.4, 1.3, 2.8, 0x4A4D52, METAL).caja(1.7, 3.3, 0, 1.3, 1.0, 2.0, 0x8C8A7E, METAL)
    m.tubo((.1, 3.2, 0), (.1, 6.0, 0), .55, .52, 0x8C7A4A)
    m.tubo((.1, 5.3, 0), (.1, 6.05, 0), .56, .56, 0x15161A)
    for x in (-2.3, -.6, 1.1):
        for s in (-1, 1):
            m.tubo((x, 2.7, s * 1.2), (x + .2, 2.7, s * 2.5), .19, .15, 0x15161A, METAL)
    m.torno(4.0, 2.2, 0, [(0, 0), (.9, 0), (.85, .7), (0, .8)], 0x4A4D52, METAL)
    m.tubo((4.3, 2.7, 0), (6.6, 2.85, 0), .16, .11, 0x15161A, METAL)
    _ventanas(m, (1.4, 2.0), 3.9, 1.01, .13)
    _mastil(m, 3.0, 2, 5.6)
    _mastil(m, -4.0, 2, 5.2)
    _jarcia(m, 3.0, 2, 5.6, 3)
    _jarcia(m, -4.0, 2, 5.2, 3)
    return m


@objeto("carguero", "agua", mueve=_mecer, humo=(((-.6, 7.0, 0), 2.),), giro=-24)
def carguero(nombre=""):
    m = Malla()
    _casco(m, 16, 3.8, 2.3, 0x1E2024, 0x6E2A22)
    m.caja(-.8, 2.3, 0, 4.2, 1.7, 2.9, 0xD6CFBE).caja(-.4, 4.0, 0, 2.4, 1.1, 2.4, 0xD6CFBE)
    m.tubo((-.8, 4.6, 0), (-.8, 7.1, 0), .55, .55, 0x1E2024).tubo((-.8, 5.7, 0), (-.8, 6.3, 0), .56, .56, 0xA83428)
    _ventanas(m, (-2.4, -1.6, -.8, 0, .8), 3.2, 1.46, .14)
    _ventanas(m, (-1.1, -.4, .3), 4.6, 1.21, .14)
    for x in (4.2, -5.2):
        _mastil(m, x, 2.4, 5, .10)
        m.tubo((x, 3.3, 0), (x + 1.9, 6.0, 0), .06, tinte=0x4A3322).tubo((x, 3.3, 0), (x - 1.9, 6.0, 0), .06, tinte=0x4A3322)
        m.caja(x, 2.3, 0, 2.2, .3, 1.8, 0x5E5648, MADERA)
    return m


@objeto("tempano", "agua", mueve=lambda t: mover(0, .06 * S(t * .7), 0), giro=20)
def tempano():
    m = Malla()
    for x, z, w, h, d, g in ((-.9, 0, 2.6, 3.6, 2.2, 14), (1.1, .3, 2.2, 2.3, 2, -22), (.2, -.8, 2, 4.6, 1.7, 40), (2.3, 0, 1.6, 1.2, 1.4, 8)):
        m.placa([(-w / 2, -1), (w / 2, -1), (w * .36, h * .55), (w * .12, h), (-w * .2, h * .82), (-w * .42, h * .4)], d, 0xBFE0EC, NIEVE, mover(x, 0, z) @ girar(y=g))
    return m


@objeto("lanchas", "agua", mueve=lambda t: mover(0, .13 * S(t * 1.6), 0) @ girar(z=3.5 * S(t * 1.5)), giro=-14)
def lanchas():
    m = Malla()
    for x, z, g, tinte in ((-1.9, .4, 10, 0xB23A2B), (1.9, -.5, 168, 0x2E6E8C)):
        b = Malla()
        _casco(b, 4.2, 1.5, .7, tinte, 0xE9E2D0, mat=MADERA)
        b.caja(-.7, .6, 0, 1.1, .95, .9, 0xE9E2D0, MADERA)
        m.sumar(b, mover(x, 0, z) @ girar(y=g, z=5 if x < 0 else -6))
    return m


# ---------- Objetos grandes de tierra ----------

@objeto("bandera_chile", "suelo", mueve=lambda t: girar(y=7 * S(t * 1.3)))
def bandera_chile():
    m = Malla()
    _bandera(m, .9, 2.0, 0, 1.)
    return m.tubo((.92, 0, 0), (.92, 3.4, 0), .035, .028, 0xB8A070, MADERA).bola(.92, 3.42, 0, .06, tinte=0xE9B949, mat=METAL)


def _cuadrupedo(pelo, crin, largo=1.45, alto=1.05, cuello=.75, orejas=.12, cabeza=.52, grosor=.30, cola=True):
    """Animal de perfil, mirando a la derecha."""
    m, a = Malla(), alto
    m.bola(0, a + .12, 0, largo * .52, .33, grosor, pelo, TELA)
    m.bola(largo * .32, a + .16, 0, .34, .36, grosor * .95, pelo, TELA).bola(-largo * .34, a + .17, 0, .36, .35, grosor, pelo, TELA)
    for x in (-largo * .40, largo * .36):
        for s in (-1, 1):
            d = .07 * s
            m.capsula((x, a - .02, s * .16), (x + d, a * .48, s * .16), .11, .062, pelo, TELA)
            m.capsula((x + d, a * .48, s * .16), (x + d * .4, .10, s * .16), .062, .048, oscuro(pelo, .25), TELA)
            m.torno(x + d * .4, 0, s * .16, [(0, 0), (.08, 0), (.055, .11), (0, .11)], 0x15110E, BARNIZ)
    base, punta = (largo * .42, a + .28, 0), (largo * .42 + cuello * .48, a + .28 + cuello * .82, 0)
    m.capsula(base, punta, .21, .125, pelo, TELA)
    hocico = (punta[0] + cabeza * .80, punta[1] - cabeza * .42, 0)
    m.capsula((punta[0] + .02, punta[1] + .03, 0), hocico, .135, .080, pelo, TELA)
    m.bola(*hocico, .092, .085, .08, oscuro(pelo, .35), TELA)
    for s in (-1, 1):
        m.tubo((punta[0] - .03, punta[1] + .10, s * .07), (punta[0] - .05, punta[1] + .12 + orejas, s * .09), .035, .006, pelo, TELA)
        m.bola(punta[0] + cabeza * .30, punta[1] - .06, s * .105, .024, tinte=0x0B0908, mat=BARNIZ, n=8)
    if crin is not None:
        for i in range(7):
            k = i / 6
            m.bola(base[0] + (punta[0] - base[0]) * k - .10, base[1] + (punta[1] - base[1]) * k + .12, 0, .085, .12, .045, crin, HOJA, n=10)
    if cola:
        m.capsula((-largo * .56, a + .30, 0), (-largo * .72, a - .38, 0), .055, .085, crin if crin is not None else pelo, HOJA)
    return m


@objeto("caballo", "suelo", mueve=lambda t: mover(0, .012 * S(t * 1.8), 0) @ girar(z=.7 * S(t * 1.1)), giro=-28)
def caballo():
    m = _cuadrupedo(0x6E4226, 0x1E140E)
    m.bola(-.05, 1.38, 0, .30, .14, .31, 0x3A2418, BARNIZ).bola(.02, 1.20, 0, .32, .34, .315, 0x8C2F2B, TELA)
    return m.camino([(1.2, 1.80, .1), (.7, 1.72, .14), (.1, 1.52, .1)], .014, 0x1E140E)


@objeto("mula", "suelo", mueve=lambda t: girar(z=.6 * S(t)), giro=-28)
def mula():
    m = _cuadrupedo(0x5A4A3C, 0x2A221C, 1.3, .92, .62, .24, .5)
    for s in (-1, 1):
        m.caja(-.02, .72, s * .40, .62, .52, .26, 0x9A7B50, TELA)
    m.caja(-.02, 1.28, 0, .66, .24, .56, 0x7A5638, MADERA)
    return m.camino([(-.02, .72, .55), (-.02, 1.5, .28), (-.02, 1.5, -.28), (-.02, .72, -.55)], .016, 0x2A221C)


@objeto("llama", "suelo", mueve=lambda t: girar(z=.6 * S(t * .9)), giro=-28)
def llama():
    m = _cuadrupedo(0xD9C6A0, None, 1.0, .82, .95, .15, .30, .30, cola=False)
    m.bola(0, .98, 0, .56, .34, .33, 0xE6D6B4, HOJA).bola(-.56, 1.1, 0, .12, tinte=0xE6D6B4, mat=HOJA)
    return m.bola(.0, 1.18, 0, .30, .16, .33, 0xA8452F, TELA)


@objeto("canon", "suelo", giro=-32)
def canon():
    m = Malla()
    m.tubo((-.55, .78, 0), (1.05, .98, 0), .19, .13, 0x3A2F22, METAL).torno(1.05, .98, 0, [(.10, -.03), (.165, -.02), (.165, .05), (.09, .05)], 0x3A2F22, METAL, giro=(0, 0, -83))
    m.bola(-.60, .775, 0, .17, tinte=0x3A2F22, mat=METAL)
    for s in (-1, 1):
        m.torno(0, .55, s * .42, [(.40, -.045), (.55, -.045), (.55, .045), (.40, .045), (.40, -.045)], 0x5A3A22, MADERA, giro=(90, 0, 0), n=26)
        for i in range(5):
            a = math.pi * i / 5
            m.tubo((-.46 * C(a), .55 - .46 * S(a), s * .42), (.46 * C(a), .55 + .46 * S(a), s * .42), .032, tinte=0x5A3A22, mat=MADERA, n=6)
        m.bola(0, .55, s * .45, .10, tinte=0x2A221C, mat=METAL)
        m.capsula((.15, .66, s * .20), (-1.5, .10, s * .09), .085, .06, 0x5A3A22, MADERA)
    return m


@objeto("barricada", "suelo", luces=(((.4, .9, .5), FUEGO, 1.6),), fuego=(((.5, .75, .1), .35),), humo=(((.5, 1.2, 0), .8),))
def barricada():
    m = Malla()
    for i, (x, y, g) in enumerate(((-1.1, .0, 12), (-.2, 0, -9), (.8, 0, 6), (1.4, 0, -20), (-.7, .55, -6), (.3, .55, 14), (1.0, .55, -12))):
        m.caja(x, y, .1 * (i % 3) - .1, .85, .55, .6, 0x7A5638, MADERA, (0, g, 0))
    for x, g in ((-1.3, 52), (-.4, -48), (1.2, 46), (.6, -56)):
        m.capsula((x - .9 * C(math.radians(g)), .1, .42), (x + .9 * C(math.radians(g)), .1 + 1.5 * abs(S(math.radians(g))), .30), .07, tinte=0x4A3322, mat=MADERA)
    for x in (-1.5, -.9, 1.7):
        m.bola(x, .18, .55, .34, .19, .24, 0xA08A62, TELA)
    return m


@objeto("fogata", "suelo", luces=(((0, .6, .3), FUEGO, 2.6),), fuego=(((0, .22, 0), .55),), humo=(((0, 1.4, 0), .5),))
def fogata():
    m = Malla()
    for i in range(9):
        a = i * 2 * math.pi / 9
        m.bola(.52 * C(a), .07, .52 * S(a), .13, .10, .12, 0x4A4540, TIERRA, n=10)
    for i in range(6):
        a = i * math.pi / 3
        m.capsula((.42 * C(a), .06, .42 * S(a)), (-.06 * C(a), .42, -.06 * S(a)), .055, tinte=0x2A1C12, mat=MADERA)
    return m.bola(0, .10, 0, .26, .09, .26, 0xFF5A18, brillo=2.5)


@objeto("carpa", "suelo", luces=(((0, .8, .9), FUEGO, .9),))
def carpa():
    m = Malla()
    m.prisma([(-1.25, 0), (1.25, 0), (0, 1.75)], 0, 0, -.3, 2.2, 0xB8A680, TELA)
    m.placa([(-.36, 0), (.36, 0), (0, 1.22)], .04, 0xFF9A48, LUZ, mover(0, 0, .82), .75)
    for s in (-1, 1):
        m.tubo((s * 1.3, .85, .75), (s * 1.9, 0, 1.1), .012, tinte=0x2A221C, n=4)
    return m.tubo((0, 0, .84), (0, 1.95, .84), .035, tinte=0x4A3322, mat=MADERA)


@objeto("explosion", "suelo", mueve=lambda t: escalar(1 + .05 * S(t * 9)), luces=(((0, 1.2, .8), FUEGO, 5.),), fuego=(((0, .6, 0), 1.6), ((.6, .3, .2), .9)), humo=(((0, 2.4, 0), 2.2),))
def explosion():
    m = Malla()
    for i in range(13):
        a, r = i * 2.4, .25 + .09 * (i % 7)
        m.caja(r * 2.2 * C(a), .1 + .28 * (i % 6), r * 1.4 * S(a), .16, .1, .13, 0x2A221C, TIERRA, (i * 40, i * 70, 0))
    return m.bola(0, .12, 0, .7, .14, .5, 0xFF7A28, brillo=2.)


@objeto("fuerte_quemado", "suelo", luces=(((0, 1.0, 1.0), FUEGO, 3.6),), fuego=(((-.8, .9, .3), .8), ((.9, 1.2, .1), .7)), humo=(((0, 2.6, 0), 1.8),))
def fuerte_quemado():
    m = Malla()
    for i in range(17):
        x = -2 + i * .25
        a = 1.7 + .5 * S(i * 2.3) - (.9 if 6 < i < 10 else 0)
        m.tubo((x, 0, .05 * S(i)), (x + .05 * S(i * 3), a, 0), .125, .11, 0x2A1E16, MADERA).tubo((x + .05 * S(i * 3), a, 0), (x + .05 * S(i * 3), a + .24, 0), .11, .01, 0x1A120D, MADERA)
    m.caja(-1.5, 0, -1.1, 1.3, 2.9, 1.3, 0x33241A, MADERA).torno(-1.5, 2.9, -1.1, [(1.15, 0), (0, .9)], 0x1E1510, MADERA, n=4, giro=(0, 45, 0))
    return m.capsula((-1.2, .1, .8), (1.0, .35, .6), .11, tinte=0x1A120D, mat=MADERA)


@objeto("ruca", "suelo", luces=(((0, .8, 1.9), FUEGO, 1.1),), humo=(((.2, 2.5, 0), .5),), giro=-12)
def ruca():
    m = Malla()
    m.torno(0, 0, 0, curva([(1.75, 0), (1.78, .5), (1.62, 1.1), (1.15, 1.8), (.5, 2.3), (0, 2.42)]), 0x8A6E3E, HOJA, fondo=.86, n=30)
    for y, r in ((.5, 1.80), (1.1, 1.65), (1.75, 1.22)):
        m.torno(0, y, 0, [(r - .03, -.04), (r + .02, 0), (r - .03, .04)], 0x5A4526, MADERA, fondo=.86, n=30)
    m.caja(0, 0, 1.44, .82, 1.25, .16, 0x1A100A, MADERA).caja(0, 0, 1.51, .66, 1.12, .06, 0xFF8A3A, LUZ, brillo=.5)
    return m.capsula((-.75, 2.22, 0), (.75, 2.22, 0), .10, tinte=0x5A4526, mat=MADERA)


@objeto("cajas", "suelo", giro=-14)
def cajas():
    m = Malla()
    for x, y, z, w, g in ((-.42, 0, 0, .72, 8), (.42, 0, -.05, .66, -10), (-.02, .72, 0, .58, 20)):
        b = Malla().caja(0, 0, 0, w, w, w, 0x8A6236, MADERA)
        for s in (-1, 1):
            for q in (0, w - .09):
                b.caja(0, q, s * w / 2, w + .02, .09, .04, 0x5E4022, MADERA)
            b.caja(s * (w / 2 - .04), 0, w / 2, .08, w, .045, 0x5E4022, MADERA)
        m.sumar(b, mover(x, y, z) @ girar(y=g))
    return m


@objeto("barriles", "suelo")
def barriles():
    m = Malla()
    for x, y, z, giro in ((-.42, 0, 0, (0, 0, 0)), (.40, 0, -.1, (0, 0, 0)), (.05, .30, .62, (0, 25, 90))):
        b = Malla().torno(0, 0, 0, curva([(.26, 0), (.32, .25), (.335, .43), (.32, .61), (.26, .86)]), 0x7A4E2A, MADERA)
        b.torno(0, .83, 0, [(.27, 0), (0, 0)], 0x5E3C20, MADERA)
        for q, r in ((.14, .305), (.30, .332), (.56, .332), (.72, .305)):
            b.torno(0, q, 0, [(r - .01, -.025), (r + .008, -.02), (r + .008, .02), (r - .01, .025)], 0x3A3A3E, METAL)
        m.sumar(b, mover(x + (.45 if y else 0), y, z) @ girar(*giro))
    return m


@objeto("botes_refugio", "suelo", luces=(((0, .4, 1.0), FUEGO, .9),), humo=(((1.0, 1.6, 0), .5),))
def botes_refugio():
    m = Malla()
    for i in range(10):
        m.bola(-2.1 + i * .46, .22, .7 + .05 * S(i), .30, .24, .28, 0x5A5A5C, TIERRA, n=10)
    for z in (-.35, .45):
        m.torno(0, .42, z, curva([(.02, -2.2), (.30, -1.7), (.48, -.8), (.52, 0), (.48, .8), (.30, 1.7), (.02, 2.2)]), 0xC9BFA6, MADERA, giro=(0, 0, 90), fondo=.95)
        m.capsula((-2.2, .92, z), (2.2, .92, z), .035, tinte=0x4A3322, mat=MADERA)
    m.caja(0, .0, .98, .55, .60, .04, 0xFF9A48, LUZ, brillo=.7)
    return m.tubo((1.0, .7, 0), (1.0, 1.5, 0), .07, tinte=0x2A2A2E, mat=METAL)


def _rueda(m, x, z, r=.42, ancho=.30):
    m.torno(x, r, z, [(0, -ancho / 2), (r * .55, -ancho / 2), (r * .6, -ancho * .4), (r * .95, -ancho / 2), (r, -ancho * .3), (r, ancho * .3), (r * .95, ancho / 2), (r * .6, ancho * .4), (r * .55, ancho / 2), (0, ancho / 2)], 0x1A1A1C, MATE, giro=(90, 0, 0))
    m.torno(x, r, z, [(0, -ancho * .55), (r * .5, -ancho * .5), (r * .5, ancho * .5), (0, ancho * .55)], 0x8A8A88, METAL, giro=(90, 0, 0))


@objeto("bulldozer", "suelo", mueve=lambda t: mover(0, .008 * S(t * 26), 0), giro=-30, humo=(((-.2, 2.7, 0), .4),))
def bulldozer():
    m, am = Malla(), 0xD99A1E
    for s in (-1, 1):
        m.prisma([(-1.25, .15), (-1.05, 0), (.95, 0), (1.15, .15), (1.15, .62), (.95, .78), (-1.05, .78), (-1.25, .62)], 0, 0, s * .72, .42, 0x24221F, METAL)
        for i in range(5):
            m.torno(-.95 + i * .46, .30, s * .95, [(0, -.03), (.2, -.03), (.2, .03), (0, .03)], 0x55524A, METAL, giro=(90, 0, 0))
        m.capsula((.2, .55, s * 1.0), (1.6, .35, s * 1.0), .08, tinte=am, mat=BARNIZ)
    m.caja(.45, .62, 0, 1.35, .82, .92, am, BARNIZ).caja(-.55, .62, 0, .95, 1.6, 1.12, am, BARNIZ)
    m.caja(-.55, 1.40, 0, .80, .62, 1.16, 0x16242E, BARNIZ).caja(-.55, 2.2, 0, 1.15, .10, 1.3, 0x3A3630, METAL)
    m.prisma([(1.62, 0), (1.80, 0), (1.70, .5), (1.86, 1.05), (1.70, 1.05), (1.56, .5)], 0, 0, 0, 2.5, 0x8A8478, METAL)
    m.tubo((.65, 1.4, .2), (.65, 2.1, .2), .06, tinte=0x24221F, mat=METAL)
    return m.bola(.0, 2.38, 0, .10, tinte=0xFF9A28, brillo=4.)


@objeto("perforadora", "suelo", luces=(((.3, 3.5, 1.2), (1., .85, .6), 1.6),), giro=-20)
def perforadora():
    m, b = Malla(), 0xC9C4B4
    m.caja(-.5, .55, 0, 3.6, .30, 1.2, 0x3A3C42, METAL).caja(-1.75, .8, 0, 1.0, 1.35, 1.25, 0xC8432B, BARNIZ).caja(-2.0, 1.45, 0, .56, .5, 1.28, 0x16242E, BARNIZ)
    for x in (-1.7, -.2, .7):
        for s in (-1, 1):
            _rueda(m, x, s * .62, .38, .26)
    h = 5.2
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.tubo((.8 + sx * .36, .8, sz * .36), (.8 + sx * .22, h, sz * .22), .045, tinte=b, mat=METAL)
    for i in range(7):
        y0, y1 = .8 + i * .63, .8 + (i + 1) * .63
        w0, w1 = .36 - .02 * i, .36 - .02 * (i + 1)
        for s in (-1, 1):
            m.tubo((.8 - w0, y0, s * w0), (.8 + w1, y1, s * w1), .024, tinte=b, mat=METAL, n=5)
            m.tubo((.8 + s * w0, y0, -w0), (.8 + s * w1, y1, w1), .024, tinte=b, mat=METAL, n=5)
    m.tubo((.8, 0, 0), (.8, h, 0), .065, tinte=0x6A6A6E, mat=METAL).bola(.8, h + .1, 0, .12, tinte=0xFFE0A0, brillo=6.)
    return m.torno(.8, 0, 0, [(.55, 0), (.4, .18), (0, .2)], 0x7A5A3E, TIERRA)


@objeto("capsula", "suelo", mueve=lambda t: mover(0, .25 + .05 * S(t), 0), luces=(((0, 1.4, .6), (1., .85, .6), .8),))
def capsula():
    m = Malla()
    m.torno(0, 0, 0, [(0, 0), (.12, .02), (.30, .30), (.30, .36)], 0xC8302B, METAL).torno(0, .36, 0, [(.31, 0), (.31, .12), (.28, .12)], 0xE9E5DA, METAL)
    m.torno(0, 1.95, 0, [(.31, 0), (.31, .12), (.30, .16), (.12, .5), (0, .52)], 0x2C4A9C, METAL).torno(0, .48, 0, [(.30, 0), (.30, .55)], 0xE9E5DA, METAL)
    for i in range(12):
        a = i * math.pi / 6
        m.tubo((.295 * C(a), 1.0, .295 * S(a)), (.295 * C(a), 1.98, .295 * S(a)), .014, tinte=0xBFC4C8, mat=METAL, n=5)
    for y in (1.25, 1.6):
        m.torno(0, y, 0, [(.295, -.018), (.315, 0), (.295, .018)], 0xBFC4C8, METAL)
    m.tubo((0, 2.45, 0), (0, 6, 0), .022, tinte=0x55585E, mat=METAL)
    return m.bola(0, 1.88, .1, .06, tinte=0xFFE8B0, brillo=5.)


@objeto("camion_aljibe", "suelo", giro=-26, luces=(((2.6, .9, 0), (1., .8, .5), .6),))
def camion_aljibe():
    m = Malla()
    m.caja(-.2, .55, 0, 4.2, .22, 1.2, 0x2A2C32, METAL)
    m.torno(-.75, 1.42, 0, curva([(0, -1.5), (.55, -1.45), (.68, -1.2), (.68, 1.2), (.55, 1.45), (0, 1.5)]), 0x3A7CA8, BARNIZ, giro=(0, 0, 90), fondo=1.0)
    for x in (-1.6, -.1):
        m.torno(x, 1.42, 0, [(.69, -.04), (.70, 0), (.69, .04)], 0xD9DDE0, METAL, giro=(0, 0, 90))
    m.caja(1.45, .6, 0, 1.15, 1.55, 1.45, 0xE6E2D6, BARNIZ).caja(1.70, 1.42, 0, .68, .55, 1.48, 0x16242E, BARNIZ)
    for x in (-1.7, -.9, 1.4):
        for s in (-1, 1):
            _rueda(m, x, s * .66)
    for s in (-1, 1):
        m.bola(2.03, .95, s * .5, .04, .1, .1, 0xFFE8B0, brillo=5.)
    return m


@objeto("desaladora", "suelo", luces=(((0, 2, 1.8), (1., .8, .5), 1.6),))
def desaladora():
    m = Malla()
    m.caja(-1.1, 0, -.5, 2.6, 1.7, 1.8, 0xB8C0C4, MURO).caja(-1.1, 1.7, -.5, 2.8, .12, 2.0, 0x3A7CA8, METAL)
    for i in range(4):
        m.caja(-2.0 + i * .6, .85, .42, .36, .42, .05, 0xFFC46B, LUZ, brillo=1.3)
    for x in (1.0, 2.3):
        m.torno(x, 0, -.5, [(.58, 0), (.58, 1.9), (.5, 2.05), (0, 2.2)], 0xD9DDE0, METAL)
    for i in range(4):
        m.capsula((-2.3, .28 + .23 * i, .85), (2.7, .28 + .23 * i, .85), .085, tinte=0x3A7CA8, mat=METAL)
    for x in (-1.6, .3, 2.0):
        m.caja(x, 0, .85, .12, 1.2, .26, 0x3A3C42, METAL)
    return m


@objeto("banca", "suelo")
def banca():
    m = Malla()
    for i in range(3):
        m.caja(0, .44, -.16 + .16 * i, 1.8, .05, .13, 0x7A4E2A, BARNIZ).caja(0, .60 + .15 * i, -.27 - .03 * i, 1.8, .12, .045, 0x7A4E2A, BARNIZ, (-10, 0, 0))
    for s in (-1, 1):
        m.camino([(s * .75, 0, .2), (s * .75, .43, .18), (s * .75, .43, -.22), (s * .75, 1.0, -.36)], .028, 0x1E2024, METAL).camino([(s * .75, .43, -.2), (s * .75, 0, -.3)], .028, 0x1E2024, METAL)
    return m


@objeto("columpio", "suelo")
def columpio():
    m = Malla()
    for s in (-1, 1):
        for q in (-1, 1):
            m.capsula((s * 1.15, 2.05, 0), (s * 1.35, 0, q * .7), .045, tinte=0xA83428, mat=METAL)
    m.capsula((-1.2, 2.05, 0), (1.2, 2.05, 0), .045, tinte=0xA83428, mat=METAL)
    for x, d in ((-.5, .28), (.5, -.12)):
        for s in (-1, 1):
            m.tubo((x + s * .2, 2.05, 0), (x + s * .2, .5, d), .012, tinte=0x8A8A88, mat=METAL, n=5)
        m.caja(x, .46, d, .5, .045, .2, 0x3A2A1E, MADERA)
    return m


@objeto("tronco", "suelo", giro=-14)
def tronco():
    m = Malla()
    m.capsula((-1.4, .30, 0), (1.4, .34, 0), .30, .26, 0x4A3524, MADERA).tubo((1.4, .34, 0), (1.62, .34, 0), .27, .27, 0xB08A5A, MADERA)
    m.capsula((-.4, .5, 0), (-.7, 1.05, .2), .08, .03, 0x4A3524, MADERA).capsula((.6, .5, 0), (.9, .9, -.1), .07, .03, 0x4A3524, MADERA)
    for i in range(5):
        m.bola(-1.1 + i * .5, .54, .08, .2, .06, .14, 0x4E6636, HOJA, n=10)
    return m


@objeto("gong", "suelo", mueve=lambda t: girar(x=2.5 * S(t * 7)))
def gong():
    m = Malla()
    for s in (-1, 1):
        m.caja(s * .75, 0, 0, .12, 2.1, .12, 0x5A3A22, MADERA).caja(s * .75, 0, 0, .16, .10, .8, 0x5A3A22, MADERA)
        m.tubo((s * .28, 1.98, 0), (s * .28, 1.62, 0), .012, tinte=0x1E140E, n=5)
    m.caja(0, 2.0, 0, 1.9, .14, .16, 0x5A3A22, MADERA)
    return m.torno(0, 1.18, 0, [(0, .10), (.12, .10), (.18, .04), (.45, .03), (.50, -.03), (.48, -.05), (0, -.03)], 0xC89A3C, METAL, giro=(90, 0, 0), n=36)


@objeto("arco", "suelo")
def arco():
    m, b = Malla(), 0xF4F4F0
    for s in (-1, 1):
        m.capsula((s * 2.2, 0, 0), (s * 2.2, 1.9, 0), .055, tinte=b).capsula((s * 2.2, 1.9, 0), (s * 2.2, 0, -1.1), .025, tinte=b)
    m.capsula((-2.2, 1.9, 0), (2.2, 1.9, 0), .055, tinte=b)
    for i in range(23):
        m.tubo((-2.2 + i * .2, 1.88, -.02), (-2.2 + i * .2, .0, -1.08), .007, tinte=0xC8CCD0, n=3)
    for i in range(10):
        k = i / 9
        m.tubo((-2.2, 1.88 - 1.88 * k, -.02 - 1.06 * k), (2.2, 1.88 - 1.88 * k, -.02 - 1.06 * k), .007, tinte=0xC8CCD0, n=3)
    return m


@objeto("pelota", "suelo", mueve=lambda t: mover(0, .14, 0) @ girar(x=t * 30, z=t * 14) @ mover(0, -.14, 0))
def pelota():
    m = Malla().bola(0, .14, 0, .14, tinte=0xF4F4F0, mat=BARNIZ, n=24)
    f = (1 + 5 ** .5) / 2
    for a in (-1, 1):
        for b in (-f, f):
            for p in ((0, a, b), (a, b, 0), (b, 0, a)):
                q = np.array(p) / math.hypot(1, f)
                m.bola(q[0] * .117, .14 + q[1] * .117, q[2] * .117, .043, tinte=0x15161A, mat=BARNIZ, n=8)
    return m


@objeto("sacos", "suelo", giro=-10)
def sacos():
    m = Malla()
    for i, (x, y, z) in enumerate(((-.62, .19, 0), (.10, .19, .05), (.80, .19, -.05), (-.28, .52, 0), (.46, .52, 0), (.08, .84, .02))):
        m.bola(x, y, z, .42, .20, .29, claro(0xA08A62, .04 * (i % 3)), TELA, (0, 9 * S(i * 3), 3 * S(i))).bola(x + .42, y + .02, z, .06, .07, .05, 0x7A6844, TELA)
    return m


# ---------- Objetos de mano ----------

@objeto("carta", "mano")
def carta():
    m = Malla().caja(0, 0, .05, .21, .28, .006, 0xE9DDBB, TELA, (-24, 0, 4))
    for i in range(6):
        m.caja(0, .045 + i * .035, .0545 - .0155 * i, .15 - .03 * (i % 3), .008, .003, 0x4A3A2A, giro=(-24, 0, 4), bisel=.001)
    return m


@objeto("espada", "mano")
def espada():
    m = Malla().placa([(-.02, .06), (.02, .06), (.016, .82), (0, .90), (-.016, .82)], .010, 0xD9DDE0, METAL)
    return m.tubo((0, -.08, 0), (0, .05, 0), .016, tinte=0x3A2418).caja(0, .045, 0, .20, .024, .035, 0xC89A3C, METAL).bola(0, -.10, 0, .028, tinte=0xC89A3C, mat=METAL)


@objeto("lanza", "mano")
def lanza():
    m = Malla().tubo((0, -.95, 0), (0, 1.65, 0), .017, .014, 0x6E4A2A, MADERA)
    return m.placa([(-.04, 1.68), (0, 1.62), (.04, 1.68), (0, 1.96)], .014, 0xBFC4C8, METAL).capsula((0, 1.55, 0), (0, 1.63, 0), .026, tinte=0xA8322A, mat=HOJA)


@objeto("pala", "mano")
def pala():
    m = Malla().tubo((0, -.45, 0), (0, .62, 0), .018, tinte=0x8A6236, mat=MADERA)
    return m.placa([(-.12, -.45), (.12, -.45), (.12, -.70), (0, -.84), (-.12, -.70)], .016, 0x6A6E74, METAL).tubo((-.06, .62, 0), (.06, .62, 0), .018, tinte=0x8A6236)


@objeto("catalejo", "mano")
def catalejo():
    m = Malla()
    for a, b, r in ((-.06, .08, .026), (.08, .21, .032), (.21, .36, .039)):
        m.tubo((0, .05, a), (0, .05, b), r, tinte=0x7A4E2A if r == .032 else 0xC89A3C, mat=METAL)
    return m


@objeto("farol", "mano", luces=(((0, -.12, .1), FUEGO, 1.3),))
def farol():
    m = Malla().torno(0, -.28, 0, [(0, 0), (.075, 0), (.075, .03), (.06, .04)], 0x2A2A2E, METAL).bola(0, -.15, 0, .038, .062, .038, 0xFFB050, brillo=7.)
    m.torno(0, -.05, 0, [(.075, 0), (.05, .035), (.02, .05), (0, .05)], 0x2A2A2E, METAL)
    for i in range(4):
        a = i * math.pi / 2 + .78
        m.tubo((.065 * C(a), -.26, .065 * S(a)), (.065 * C(a), -.05, .065 * S(a)), .006, tinte=0x2A2A2E, mat=METAL, n=5)
    return m.camino([(-.05, -.02, 0), (-.03, .03, 0), (.03, .03, 0), (.05, -.02, 0)], .005, 0x2A2A2E, METAL)


@objeto("telefono", "mano")
def telefono():
    m = Malla().capsula((0, -.09, .02), (0, .10, .02), .017, tinte=0x15161A, mat=BARNIZ)
    for y in (-.10, .11):
        m.torno(0, y, .02, [(0, .055), (.036, .05), (.040, .02), (.02, 0), (0, 0)], 0x15161A, BARNIZ, giro=(90, 0, 0))
    return m


@objeto("vaso", "mano")
def vaso():
    return Malla().torno(0, -.04, .02, [(0, 0), (.034, 0), (.042, .13), (.038, .13), (.037, .10)], 0xBFD8E0, BARNIZ).torno(0, .055, .02, [(.037, 0), (0, 0)], 0x5AA8D0, BARNIZ)


# ---------- Objetos para primeros planos: miden entre 20 y 40 cm ----------

@objeto("radio", "icono")
def radio():
    m = Malla().caja(0, 0, 0, .42, .27, .16, 0x6E3F1E, BARNIZ, bisel=.03).bola(-.09, .135, .078, .082, .082, .012, 0xC9B07A, TELA)
    for i in range(5):
        m.caja(-.09, .075 + i * .028, .088, .14, .007, .006, 0x3A2418)
    m.caja(.11, .16, .08, .13, .055, .012, 0xFFC46B, LUZ, brillo=1.6)
    for x in (.07, .15):
        m.torno(x, .08, .08, [(.024, 0), (.024, .02), (0, .024)], 0xE9DDBB, BARNIZ, giro=(90, 0, 0))
    return m


@objeto("estufa", "icono", luces=(((0, .12, .25), FUEGO, .5),))
def estufa():
    m = Malla().torno(0, .06, 0, [(0, 0), (.13, 0), (.14, .02), (.13, .30), (.15, .32), (.10, .36), (0, .37)], 0x2A2A2E, METAL)
    m.caja(0, .12, .125, .12, .10, .02, 0xFF7A28, LUZ, brillo=2.).tubo((0, .40, 0), (0, .60, 0), .04, tinte=0x2A2A2E, mat=METAL)
    for i in range(3):
        m.capsula((.1 * C(i * 2.1 + .5), .08, .1 * S(i * 2.1 + .5)), (.13 * C(i * 2.1 + .5), 0, .13 * S(i * 2.1 + .5)), .012, tinte=0x2A2A2E, mat=METAL)
    return m


@objeto("reloj", "icono")
def reloj():
    m = Malla().torno(0, .19, 0, [(0, -.03), (.17, -.03), (.185, 0), (.18, .035), (.155, .04)], 0xB08A3C, METAL, giro=(90, 0, 0), n=36)
    m.torno(0, .19, .026, [(.157, 0), (0, .0)], 0xF1E8D2, MATE, giro=(90, 0, 0), n=36)
    for i in range(12):
        a = i * math.pi / 6
        m.capsula((.125 * S(a), .19 + .125 * C(a), .030), (.142 * S(a), .19 + .142 * C(a), .030), .005, tinte=0x15110E, n=6)
    m.capsula((0, .19, .034), (-.055, .26, .034), .007, tinte=0x15110E).capsula((0, .19, .036), (.03, .305, .036), .005, tinte=0x15110E)
    m.bola(0, .395, 0, .028, tinte=0xB08A3C, mat=METAL)
    for s in (-1, 1):
        m.capsula((s * .10, .04, 0), (s * .14, 0, 0), .014, tinte=0xB08A3C, mat=METAL)
    return m


@objeto("gota", "icono", mueve=lambda t: mover(0, .05 + .012 * S(t * 2), 0))
def gota():
    return Malla().torno(0, 0, 0, curva([(0, 0), (.075, .02), (.105, .09), (.085, .17), (.035, .26), (0, .33)]), 0x3FA0D8, METAL, n=28)


@objeto("pan", "icono")
def pan():
    m = Malla()
    for x, z, g in ((-.10, 0, 12), (.12, .05, -16)):  # marraquetas
        b = Malla()
        for s in (-1, 1):
            for q in (-1, 1):
                b.bola(s * .055, .055, q * .040, .072, .058, .052, 0xC88A3E, TIERRA)
        m.sumar(b, mover(x, 0, z) @ girar(y=g))
    return m


@objeto("oro", "icono", luces=(((0, .3, .3), (1., .7, .2), .3),))
def oro():
    m = Malla()
    for i, (x, y) in enumerate(((-.15, 0), (0, 0), (.15, 0), (-.075, .085), (.075, .085), (0, .17))):
        m.prisma([(-.068, 0), (.068, 0), (.050, .08), (-.050, .08)], x, y, 0, .26, 0xE9A820, METAL, (0, 4 * S(i * 5), 0))
    return m


@objeto("municion", "icono")
def municion():
    m = Malla()
    for i in range(5):
        x = -.16 + i * .08
        m.torno(x, 0, .02 * S(i * 4), [(0, 0), (.030, 0), (.030, .012), (.026, .018), (.026, .17), (.020, .19)], 0xC89A3C, METAL)
        m.torno(x, .19, .02 * S(i * 4), curva([(.020, 0), (.019, .04), (.010, .09), (0, .11)]), 0x8A4A2A, METAL)
    return m


@objeto("telegrama", "icono")
def telegrama():
    m = Malla().caja(0, .0, 0, .36, .26, .008, 0xE0CC94, TELA, (-14, 0, 0)).caja(0, .195, -.04, .30, .035, .006, 0x2A3A5A, giro=(-14, 0, 0), bisel=.002)
    for i in range(4):
        m.caja(-.02 * (i % 2), .035 + i * .037, -.002 - .009 * i, .28 - .05 * (i % 2), .012, .004, 0x3A2A1E, giro=(-14, 0, 0), bisel=.001)
    return m


@objeto("persona", "icono")
def figurita():
    """Ficha con forma de persona, para contar gente."""
    m = Malla().torno(0, 0, 0, curva([(.095, 0), (.10, .02), (.062, .06), (.052, .13), (.07, .20), (.035, .245), (.03, .26)]), 0xC8863C, BARNIZ)
    return m.bola(0, .31, 0, .062, tinte=0xC8863C, mat=BARNIZ)


@objeto("cuna", "icono", mueve=lambda t: girar(z=5 * S(t * 2)))
def cuna():
    m = Malla()
    for s in (-1, 1):
        m.camino([(s * .17, .05, -.10), (s * .17, .015, -.05), (s * .17, 0, 0), (s * .17, .015, .05), (s * .17, .05, .10)], .012, 0x8A5A32, BARNIZ).caja(s * .18, .06, 0, .02, .20, .18, 0x8A5A32, BARNIZ)
        for i in range(8):
            m.tubo((-.155 + i * .044, .08, s * .08), (-.155 + i * .044, .22, s * .08), .006, tinte=0x8A5A32, mat=BARNIZ, n=6)
        m.capsula((-.18, .22, s * .08), (.18, .22, s * .08), .010, tinte=0x8A5A32, mat=BARNIZ)
    return m.caja(0, .07, 0, .35, .05, .16, 0xE9E2D0, TELA).bola(.10, .14, 0, .05, .03, .06, 0xF4F0E4, TELA).bola(-.03, .125, 0, .13, .03, .075, 0xD98A9A, TELA)


@objeto("casa", "icono", luces=(((0, .1, .25), (1., .7, .35), .4),))
def casa():
    m = Malla().caja(0, 0, 0, .30, .19, .22, 0xD8C8A0, MURO).prisma([(-.20, 0), (.20, 0), (0, .14)], 0, .19, 0, .27, 0x9A3B2A, MADERA)
    m.caja(0, 0, .11, .065, .12, .012, 0x4A2C18, MADERA).caja(.10, .22, -.03, .04, .14, .04, 0x8A5A42, LADRILLO)
    for s in (-1, 1):
        m.caja(s * .092, .075, .11, .055, .055, .010, 0xFFC46B, LUZ, brillo=1.8)
    return m


@objeto("sonda", "icono")
def sonda():
    m = Malla().tubo((0, .16, 0), (0, .42, 0), .045, tinte=0x8A8E94, mat=METAL).torno(0, 0, 0, [(0, 0), (.055, .03), (.075, .10), (.06, .17), (.03, .18)], 0x55585E, METAL)
    for i in range(9):
        m.bola(.06 * C(i * .7), .045 + .012 * (i % 3), .06 * S(i * .7), .016, tinte=0xE9A820, mat=METAL, n=8)
    return m


@objeto("mapa_ruta", "icono")
def mapa_ruta():
    m = Malla().caja(0, 0, 0, .42, .30, .008, 0xD9C48C, TELA, (-20, 0, 0))
    f = lambda x, y: (x, y * C(math.radians(20)), -y * S(math.radians(20)) + .010)
    m.camino([f(-.14, .07), f(-.05, .15), f(.04, .11), f(.13, .22)], .006, 0xB23A2B)
    return m.bola(*f(-.14, .07), .013, tinte=0x15110E).bola(*f(.13, .22), .015, tinte=0xB23A2B)


@objeto("ficha", "icono")
def ficha():
    m = Malla()
    for x, z, g in ((-.10, 0, 20), (.12, .04, -14), (0, -.06, 0)):
        b = Malla().torno(0, .115, 0, [(0, -.012), (.115, -.012), (.115, .012), (.095, .012), (.095, .006), (0, .006)], 0xB0703A, METAL, giro=(82, 0, 0), n=30)
        b.torno(0, .117, .014, [(.040, -.004), (.040, .004), (.026, .004), (.026, -.004)], 0x6E3F1E, METAL, giro=(82, 0, 0))
        m.sumar(b, mover(x, 0, z) @ girar(y=g))
    return m


@objeto("jeringa", "icono")
def jeringa():
    m = Malla()
    m.tubo((0, .11, 0), (0, .30, 0), .032, tinte=0xD8E6EA, mat=BARNIZ).tubo((0, .115, 0), (0, .21, 0), .033, tinte=0x4FB0A0, mat=BARNIZ).tubo((0, .07, 0), (0, .11, 0), .012, .024, 0xD8E6EA)
    m.tubo((0, 0, 0), (0, .07, 0), .003, .005, 0xBFC4C8, METAL).tubo((0, .30, 0), (0, .41, 0), .010, tinte=0xE9E5DA).torno(0, .41, 0, [(0, 0), (.032, 0), (.032, .012), (0, .012)], 0xE9E5DA)
    m.caja(0, .295, 0, .12, .012, .04, 0xE9E5DA)
    return Malla().sumar(m, mover(.10, .02, 0) @ girar(z=32))


@objeto("corona", "icono")
def corona():
    m = Malla().torno(0, 0, 0, [(.135, 0), (.145, 0), (.145, .055), (.135, .055)], 0xE9A820, METAL, n=36).torno(0, .01, 0, curva([(.13, 0), (.125, .08), (.06, .13), (0, .135)]), 0x7A1E2A, TELA)
    for i in range(8):
        a = i * math.pi / 4
        x, z = .14 * C(a), .14 * S(a)
        m.tubo((x, .05, z), (x * 1.08, .15, z * 1.08), .030, .006, 0xE9A820, METAL).bola(x * 1.08, .165, z * 1.08, .015, tinte=0xE9A820, mat=METAL)
        m.bola(x * 1.04, .028, z * 1.04, .013, tinte=(0xB8202B, 0x2C6AA8)[i % 2], mat=BARNIZ)
    return m


@objeto("volcan", "icono", luces=(((0, .4, .1), FUEGO, .5),), humo=(((0, .42, 0), .22),))
def volcan():
    m = Malla()
    m.torno(0, 0, 0, curva([(.26, 0), (.18, .08), (.10, .21), (.055, .30)]), 0x4A4038, TIERRA, n=30).torno(0, .225, 0, curva([(.094, 0), (.075, .035), (.058, .078)]), 0xE6ECEE, NIEVE)
    m.torno(0, .295, 0, [(.050, 0), (0, -.01)], 0xFF5A18, brillo=4.)
    for g in (15, 100, 160):
        a = math.radians(g)
        m.camino([(.055 * C(a), .30, .055 * S(a)), (.095 * C(a), .22, .095 * S(a)), (.15 * C(a + .15), .125, .15 * S(a + .15))], .009, 0xFF5A18, brillo=3.)
    return m
