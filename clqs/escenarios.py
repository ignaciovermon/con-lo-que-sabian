"""Lugares 3D, luz según el tono, clima y mapa. La acción ocurre alrededor del origen; el fondo queda hacia -z."""
import math
from functools import lru_cache
from typing import Callable, NamedTuple

import numpy as np

from . import datos
from .dibujo import claro, oscuro
from .formas import AGUA, BALDOSA, BARNIZ, HOJA, LADRILLO, LUZ, MADERA, MATE, METAL, MURO, NIEVE, TELA, TIERRA, Malla, color, curva, girar, mover, ruido
from .motor import Ambiente
from .objetos import FUEGO, OBJETOS, _bandera, _caras

S, C = math.sin, math.cos


class Lugar(NamedTuple):
    malla: Callable | None = None
    suelo: float | None = None       # altura del piso, si se puede pisar
    agua: float | None = None        # distancia a la que flotan los barcos
    interior: tuple | None = None    # posición de la lámpara
    ambiente: dict = {}              # cambios al ambiente del tono
    luces: tuple = ()
    fuego: tuple = ()
    humo: tuple = ()


LUGARES: dict[str, Lugar] = {}


def lugar(nombre, suelo=0., **k):
    def f(g):
        g = lru_cache(1)(g)
        LUGARES[nombre] = Lugar(g, suelo, **k)
        return g
    return f


# ---------- Tonos: hora del día y color de la luz ----------

TONOS = {
    "neutro": Ambiente(sol=(2.3, 1.62, 1.02), sol_dir=(-.62, .52, .50), arriba=(.13, .17, .25), abajo=(.09, .07, .05), cielo=(.07, .13, .24), horizonte=(.38, .25, .15),
                       niebla=(.17, .125, .095), densidad=.010, nubes=.7),
    "calido": Ambiente(sol=(2.9, 1.42, .58), sol_dir=(.80, .34, .38), arriba=(.12, .12, .17), abajo=(.10, .06, .035), cielo=(.09, .09, .17), horizonte=(.62, .27, .08),
                       niebla=(.25, .125, .06), densidad=.011, nubes=.8),
    "tension": Ambiente(sol=(1.75, .62, .24), sol_dir=(-.85, .30, .28), arriba=(.055, .055, .085), abajo=(.05, .025, .015), cielo=(.018, .020, .036), horizonte=(.34, .095, .032),
                        niebla=(.13, .045, .022), densidad=.020, nubes=1., exposicion=1.15),
    "noche": Ambiente(sol=(.36, .46, .72), sol_dir=(.55, .62, .45), arriba=(.030, .045, .090), abajo=(.012, .014, .022), cielo=(.004, .009, .028), horizonte=(.022, .046, .105),
                      niebla=(.014, .026, .058), densidad=.018, estrellas=1., nubes=.35, exposicion=1.35, puntos=(((-1.6, 1.9, 2.0), (.95, .45, .17), 1.35),)),
    "frio": Ambiente(sol=(.95, 1.12, 1.35), sol_dir=(-.45, .50, .60), arriba=(.13, .18, .26), abajo=(.08, .10, .13), cielo=(.09, .15, .24), horizonte=(.22, .30, .38),
                     niebla=(.13, .18, .24), densidad=.014, nubes=.9),
    "gris": Ambiente(sol=(.95, .90, .84), sol_dir=(.40, .62, .58), arriba=(.13, .14, .16), abajo=(.07, .065, .06), cielo=(.11, .12, .14), horizonte=(.20, .19, .185),
                     niebla=(.13, .125, .12), densidad=.017, nubes=1.),
}
_LAMPARAS = {  # color de la lámpara, luz ambiente, exposición y velas que ayudan
    "neutro": ((1.95, 1.25, .68), (.060, .058, .062), 1., ()), "calido": ((2.2, 1.18, .50), (.062, .046, .036), 1., ()),
    "tension": ((1.45, .54, .20), (.026, .022, .026), 1.15, ()), "noche": ((.42, .60, 1.08), (.020, .030, .058), 1.3, (((-1.1, 1.0, 1.2), (1., .45, .15), .95),)),
    "frio": ((1.0, 1.28, 1.6), (.055, .070, .095), 1., ()), "gris": ((1.25, 1.12, .98), (.055, .055, .058), 1., ()),
}


def ambiente(nombre, tono, t=0.):
    """Luz de un lugar con un tono. En los interiores la lámpara tiembla apenas."""
    l, a = LUGARES[nombre], TONOS[tono]
    if l.interior:
        sol, amb, expo, velas = _LAMPARAS[tono]
        pulso = 1 + .035 * S(t * 9.3) * S(t * 3.1) + .02 * S(t * 21)
        a = a._replace(lampara=l.interior, sol=tuple(x * pulso for x in sol), arriba=amb, abajo=tuple(x * .6 for x in amb), cielo=(.004, .009, .022), horizonte=(.010, .020, .045),
                       niebla=tuple(x * .035 + y * .4 for x, y in zip(sol, amb)), densidad=.028, exposicion=expo, puntos=velas)
    cambios = dict(l.ambiente)
    if "tinte" in cambios:
        q = cambios.pop("tinte")
        a = a._replace(**{c: tuple(x * y for x, y in zip(getattr(a, c), q)) for c in ("sol", "horizonte", "niebla", "cielo")})
    if "bruma" in cambios:
        a = a._replace(densidad=a.densidad * cambios.pop("bruma"))
    return a._replace(**cambios, puntos=a.puntos + l.luces)


# ---------- Piezas de paisaje ----------

def _piso(m, tinte, mat=TIERRA, f=None, ancho=70, fondo=90):
    """Terreno plano donde se actúa y cada vez más ondulado hacia el fondo."""
    f = f or (lambda x, z: (ruido(x * .16, z * .16, 3) - .5) * 1.6)
    lejos = lambda x, z: np.clip((np.hypot(x * .8, np.minimum(z, 0)) - 5) / 9, 0, 1)
    m.relieve(lambda x, z: f(x, z) * lejos(x, z), -ancho, ancho, -fondo, 45, 56, 52, tinte, mat)
    return lambda x, z: float(f(np.array([[x]], float), np.array([[z]], float))[0, 0] * lejos(np.array([[x]]), np.array([[z]]))[0, 0])


def _montes(m, tinte, alto, z=-62, nieve=None, semilla=1, ancho=95, base=-2., mat=TIERRA, paso=.075):
    """Cordón de cerros con filos. `nieve` es la altura desde la que se ve blanca."""
    def f(x, q):
        k = np.clip(1 - np.abs(q - z) / 20, 0, 1)
        r = 1 - np.abs(2 * ruido(x * paso + semilla * 9, q * paso, semilla, 5) - 1)
        return base + alto * k ** .8 * (.25 + 1.0 * r ** 1.6)

    def pinta(x, y, q):
        a, b = np.array(color(tinte)), np.array(color(0xE9F0F4))
        if nieve is None:
            return np.broadcast_to(a, (len(x), 3))
        k = np.clip((y - nieve + 3 * (ruido(x * .5, q * .5, 5) - .5)) / 1.6, 0, 1)[:, None]
        return a * (1 - k) + b * k
    m.relieve(f, -ancho, ancho, z - 20, z + 20, 104, 20, pinta, mat)


def _mar(m, tinte=0x0E3A4A, y=0., hasta=60., oleaje=.55, ancho=160):
    m._poner([(-ancho, y, hasta), (ancho, y, hasta), (ancho, y, -190), (-ancho, y, -190)], [(0, 1, 0)] * 4, [0, 1, 2, 0, 2, 3], tinte, AGUA, oleaje)


def _pino(m, x, y, z, e=1., tinte=0x2E4A34, araucaria=False):
    if araucaria:
        m.tubo((x, y, z), (x, y + 5.6 * e, z), .20 * e, .11 * e, 0x4A3A2C, MADERA)
        for i, r in enumerate((1.9, 1.7, 1.2, .7)):
            m.torno(x, y + (3.9 + i * .55) * e, z, [(0, -.06), (r * e, .10 * e), (r * .92 * e, .24 * e), (0, .32 * e)], claro(tinte, .03 * i), HOJA, n=12)
        return
    m.tubo((x, y, z), (x, y + 1.2 * e, z), .15 * e, .12 * e, 0x3E2C20, MADERA)
    for i in range(5):
        r = (1.35 - .24 * i) * e
        m.torno(x, y + (.75 + i * .82) * e, z, [(0, 0), (r, -.10 * e), (r * .35, .95 * e), (0, 1.25 * e)], claro(tinte, .02 * i), HOJA, n=11)


def _arbol(m, x, y, z, e=1., tinte=0x46602F, alamo=False):
    m.tubo((x, y, z), (x, y + 1.8 * e, z), .14 * e, .10 * e, 0x4A3626, MADERA)
    if alamo:
        return m.torno(x, y, z, curva([(.1 * e, .8 * e), (.55 * e, 1.8 * e), (.50 * e, 3.8 * e), (0, 6.2 * e)]), tinte, HOJA, n=12)
    for dx, dy, dz, r in ((0, 2.7, 0, 1.0), (.7, 2.3, .2, .72), (-.7, 2.4, -.1, .75), (.1, 3.3, -.3, .7)):
        m.bola(x + dx * e, y + dy * e, z + dz * e, r * e, r * .82 * e, r * e, tinte, HOJA, n=13)


def _roca(m, x, y, z, r, tinte=0x565550, mat=TIERRA):
    m.bola(x, y, z, r, r * .68, r * .85, tinte, mat, (0, x * 50, 14 * S(x * 7)), n=11)


def _casa(m, x, y, z, w, h, d, muro, techo=0x5E2A22, giro=0., ventanas=2, luz=True, mat=MURO):
    b = Malla().caja(0, 0, 0, w, h, d, muro, mat).prisma([(-d * .60, 0), (d * .60, 0), (0, d * .36)], 0, h, 0, w * 1.1, techo, MADERA, (0, 90, 0))
    b.caja(-w * .28, 0, d / 2, min(.95, w * .24), min(2.0, h * .72), .06, 0x3A2418, MADERA)
    for i in range(ventanas):
        x0 = w * (.05 + .30 * i)
        b.caja(x0, h * .40, d / 2, w * .19 + .1, h * .32, .05, oscuro(muro, .45), MADERA)
        b.caja(x0, h * .42, d / 2 + .02, w * .19, h * .28, .05, 0xFFB45A if luz and (i + int(x)) % 3 else 0x1A2836, LUZ if luz and (i + int(x)) % 3 else BARNIZ, brillo=1.1 if luz and (i + int(x)) % 3 else 0.)
    m.sumar(b, mover(x, y, z) @ girar(y=giro))


def _torre(m, x, z, w, h, d, tinte, semilla):
    """Edificio moderno con ventanas, algunas encendidas."""
    m.caja(x, -.5, z, w, h, d, tinte, BARNIZ, bisel=.06)
    azar, pisos, cols = np.random.default_rng(semilla), int(h / 1.15), max(2, int(w / 1.1))
    for i in range(1, pisos):
        for j in range(cols):
            k = azar.random()
            m.caja(x - w / 2 + (j + .5) * w / cols, i * 1.15 - .3, z + d / 2, w / cols * .66, .62, .05, 0xFFC878 if k > .55 else 0x22364A, LUZ if k > .55 else BARNIZ, brillo=.5 + k if k > .55 else 0., bisel=.005)


# ---------- Mar ----------

def _cubierta_chica(m):
    """Borde de madera desde donde se mira el agua."""
    for i in range(12):
        m.caja(-3.3 + i * .6, -.14, 1.2, .57, .14, 4.6, claro(0x6E4E32, .05 * (i % 3)), MADERA)


@lugar("mar", None, agua=-9.)
def mar():
    m = Malla()
    _mar(m)
    return m


@lugar("mar_hielo", None, agua=-9., ambiente={"tinte": (.75, .95, 1.15)})
def mar_hielo():
    m = Malla()
    _mar(m, 0x123E50, oleaje=.25)
    azar = np.random.default_rng(4)
    for _ in range(70):
        x, z, r = azar.uniform(-26, 26), azar.uniform(-46, 2), azar.uniform(.5, 1.9)
        if abs(x) > 3 or z > -5 or z < -13:
            m.torno(x, -.06, z, [(r, 0), (r * .94, .20), (0, .24)], 0xDCEBF2, NIEVE, fondo=azar.uniform(.5, .9), n=8, giro=(0, azar.uniform(0, 90), 0))
    _montes(m, 0x8FA9B8, 15, -75, 0, 3)
    return m


@lugar("estrecho", None, agua=-9.)
def estrecho():
    m = Malla()
    _mar(m, 0x123846)
    _montes(m, 0x3E4A48, 17, -60, 8, 5)
    return m


@lugar("costa_rocosa", None, agua=-10.)
def costa_rocosa():
    m = Malla()
    _mar(m, 0x0F4250)
    _montes(m, 0x8A6A4A, 13, -58, None, 6)
    for x, z, r in ((-3.4, -3, 1.3), (3.6, -4, 1.5), (-5.5, -7, 1.8), (5.6, -9, 1.9), (-2.6, .5, .8), (2.8, .2, .9)):
        _roca(m, x, 0, z, r, 0x3E3A36)
    return m


@lugar("lago", None, agua=-9.)
def lago():
    m = Malla()
    _mar(m, 0x15424C, oleaje=.18)
    _montes(m, 0x35503A, 9, -48, None, 7, mat=HOJA)
    _montes(m, 0x5A6A70, 26, -88, 12, 8)
    return m


def _muelle(m):
    for i in range(34):
        m.caja(0, -.16, 11.6 - i * .42, 11, .16, .40, claro(0x6A4C34, .06 * (i % 3)), MADERA)
    for x in (-3.6, 3.6):
        for z in (-2.2, .6):
            m.tubo((x, -1.5, z), (x, .62, z), .17, .15, 0x3E2C20, MADERA).torno(x, .60, z, [(.19, 0), (.17, .06), (0, .07)], 0x2A2A2E, METAL)


@lugar("puerto", agua=-10.)
def puerto():
    m = Malla()
    _mar(m, 0x0F3644, -.8, oleaje=.3)
    _muelle(m)
    _montes(m, 0x4A4638, 9, -52, None, 9, base=-1.5)
    for i, c in enumerate((0xB0563A, 0xC9A050, 0x5A7E8C, 0xA8433A, 0xD0BE94, 0x6A8A5E, 0xB87A4A)):
        _casa(m, -15 + i * 5, -.6 + 1.2 * (i % 2), -31 - 2 * (i % 2), 4, 2.8, 3, c)
    return m


@lugar("puerto_1939", agua=-10.)
def puerto_1939():
    m = Malla()
    _mar(m, 0x12313C, -.8, oleaje=.25)
    _muelle(m)
    for i in range(6):
        _casa(m, -17 + i * 7, -.8, -34, 6, 5, 5, (0x7A5A4A, 0x8A7A64, 0x6A6460)[i % 3], 0x33302E, mat=LADRILLO)
    for x in (-7, 8):  # grúas
        m.tubo((x, -.8, -20), (x, 8, -20), .25, .18, 0x2E3238, METAL).tubo((x, 7, -20), (x + 5, 10.5, -19), .16, .08, 0x2E3238, METAL).tubo((x + 5, 10.5, -19), (x + 5, 5, -19), .03, tinte=0x2E3238)
    return m


@lugar("costa")
def costa():
    m = Malla()
    m.relieve(lambda x, z: np.where(z > -5, 0, (z + 5) * .16) + .05 * ruido(x, z), -60, 60, -12, 45, 60, 60, 0xC2A274, TIERRA)
    _mar(m, 0x145060, -.45, hasta=-5.8)
    _montes(m, 0x6A5C48, 9, -66, None, 11)
    for x, z, r in ((-4.4, -5, 1.0), (5, -5.6, 1.3), (-6.4, -7, 1.5)):
        _roca(m, x, -.1, z, r)
    return m


@lugar("cubierta")
def cubierta():
    m = Malla()
    _mar(m, 0x0E3444, -2.6, oleaje=.6)
    for i in range(18):
        m.caja(-3.9 + i * .46, -.1, 3.6, .44, .1, 16.4, claro(0x7A5838, .05 * (i % 3)), MADERA)
    for s in (-1, 1):
        for y in (.5, .95):
            m.capsula((s * 3.5, y, 3.6), (s * 3.2, y, -4.4), .045, tinte=0x4A3322, mat=MADERA)
        for i in range(8):
            m.tubo((s * (3.5 - .04 * i), 0, 3.4 - i * 1.1), (s * (3.5 - .04 * i), 1.0, 3.4 - i * 1.1), .05, tinte=0x4A3322, mat=MADERA)
    for y in (.5, .95):
        m.capsula((-3.2, y, -4.4), (3.2, y, -4.4), .05, tinte=0x4A3322, mat=MADERA)
    m.tubo((1.5, 0, -3), (1.5, 11, -3), .20, .15, 0x5A3E28, MADERA).tubo((-2, 6.2, -2.9), (5, 6.2, -2.9), .11, tinte=0x4A3322, mat=MADERA)
    for s in (-1, 1):
        for j in range(3):
            m.tubo((1.5 + s * (1.4 + .4 * j), .9, -3.6), (1.5, 8, -3), .018, tinte=0x1E1712, n=5)
    m.torno(-2.2, 0, -3.1, curva([(.30, 0), (.36, .3), (.36, .55), (.28, .9)]), 0x6E4A2C, MADERA).torno(-2.2, .88, -3.1, [(.28, 0), (0, 0)], 0x5E3C20, MADERA)
    return m


# ---------- Tierra ----------

@lugar("isla_helada", ambiente={"tinte": (.8, .97, 1.12)})
def isla_helada():
    m = Malla()
    m.relieve(lambda x, z: np.where(z > -6, 0, (z + 6) * .2) + .16 * ruido(x * .7, z * .7), -60, 60, -14, 45, 80, 60, 0xDCE8EE, NIEVE)
    _mar(m, 0x15404F, -.7, hasta=-7.5, oleaje=.4)
    _montes(m, 0x4E585E, 24, -58, 2, 13)
    for x, z, r in ((-3.6, -4, .9), (4.2, -4.6, 1.2), (-6, -6, 1.6), (2.8, -6, .7)):
        _roca(m, x, 0, z, r, 0x34383C)
    return m


@lugar("cordillera")
def cordillera():
    m = Malla()
    _piso(m, 0x7A6E5E)
    _montes(m, 0x6A5E54, 30, -56, 9, 2)
    _montes(m, 0x5A5450, 44, -88, 14, 4)
    for x, z, r in ((-3.8, -4, .8), (4.4, -6, 1.3), (-6, -9, 1.6), (3.0, -3, .4)):
        _roca(m, x, 0, z, r)
    return m


@lugar("desierto")
def desierto():
    m = Malla()
    _piso(m, 0xB98A5A)
    _montes(m, 0xA0704A, 12, -60, None, 3)
    for x, z, r in ((-3.6, -4, .4), (4.4, -7, .7), (-6, -10, .9)):
        _roca(m, x, 0, z, r, 0x8A6242)
    return m


@lugar("bosque")
def bosque():
    m, azar = Malla(), np.random.default_rng(8)
    y = _piso(m, 0x4A4C2E)
    for i in range(46):
        x, z = azar.uniform(-24, 24), azar.uniform(-34, -4)
        if abs(x) > 2.4 + (4 + z) * -.05 or z < -20:
            _pino(m, x, y(x, z), z, azar.uniform(.9, 1.6), (0x2A4430, 0x34502F, 0x24403A)[i % 3], i % 3 == 0)
    for x, z in ((-2.7, -2.4), (2.9, -2.8), (-3.4, -1), (3.6, .2)):
        m.bola(x, .1, z, .55, .38, .45, 0x3E5A2E, HOJA)
    _montes(m, 0x33463C, 15, -62, None, 14, mat=HOJA)
    return m


@lugar("campo")
def campo():
    m = Malla()
    y = _piso(m, 0x7A7440)
    _montes(m, 0x5A5E3C, 9, -50, None, 15)
    _montes(m, 0x6A645E, 26, -88, 13, 16)
    for i in range(9):
        _arbol(m, -17 + i * 1.7, y(-17 + i * 1.7, -24), -24, 1.1 + .1 * (i % 3), 0x4E5E2C, True)
    for x, z, e in ((7, -13, 1.3), (11, -18, 1.5), (-9, -14, 1.2)):
        _arbol(m, x, y(x, z), z, e)
    azar = np.random.default_rng(2)
    for _ in range(70):  # pasto
        x, z = azar.uniform(-6, 6), azar.uniform(-9, .5)
        if abs(x) > 1.3:
            m.tubo((x, 0, z), (x + azar.uniform(-.12, .12), azar.uniform(.18, .42), z), .03, .003, 0x8A8444, HOJA, n=4)
    return m


@lugar("campamento", luces=(((-3.0, 1.0, -3.0), FUEGO, 1.7),), fuego=(((-3.0, .2, -3.4), .5),))
def campamento():
    m = Malla()
    _piso(m, 0x6E5A42)
    _montes(m, 0x5E564E, 20, -60, 11, 17)
    for x, z, g in ((3.6, -5.4, -14), (-5.4, -7.5, 18), (1.0, -10, 4), (7, -12, -20)):
        m.sumar(OBJETOS["carpa"].malla(), mover(x, 0, z) @ girar(y=g))
    m.sumar(OBJETOS["fogata"].malla(), mover(-3.0, 0, -3.4))
    return m


@lugar("plaza_colonial")
def plaza_colonial():
    m = Malla()
    m.relieve(lambda x, z: x * 0, -40, 40, -40, 45, 2, 2, 0x8E7C64, LADRILLO)
    m.caja(0, 0, -17, 9, 6.4, 6, 0xD8C49A, MURO).prisma([(-3.4, 0), (3.4, 0), (0, 2.2)], 0, 6.4, -17, 9.4, 0x8A3E2A, MADERA, (0, 90, 0))
    for s in (-1, 1):  # torres de la iglesia
        m.caja(s * 3.6, 0, -13.6, 2.4, 9.4, 2.4, 0xE2D0A8, MURO).torno(s * 3.6, 9.4, -13.6, [(1.8, 0), (0, 2.4)], 0x8A3E2A, MADERA, n=4, giro=(0, 45, 0))
        m.caja(s * 3.6, 6.8, -12.4, .9, 1.5, .1, 0x2A2018, MADERA)
        for i in range(3):
            _casa(m, s * (9.5 + 5.2 * i), 0, -14 + 1.4 * i, 5, 3.2, 4, (0xCFA878, 0xB86A4A, 0xD8C8A0)[i], 0x7A3626, -s * 14)
    m.caja(0, 0, -13.95, 2.0, 3.4, .1, 0x4A2C18, MADERA).bola(0, 4.6, -13.95, .7, .7, .08, 0xFFB45A, LUZ, brillo=.7)
    m.torno(0, 0, -8.5, curva([(1.7, 0), (1.7, .55), (1.5, .6), (1.4, .4), (.25, .42), (.22, 1.5), (.7, 1.7), (0, 1.75)]), 0x9A9080, MURO)
    return m


@lugar("barrial")
def barrial():
    m = Malla()
    m.relieve(lambda x, z: np.clip((-z - 3) / 13, 0, 1) ** 1.3 * (6 + 5 * ruido(x * .22, z * .22, 5)), -60, 60, -60, 45, 60, 60, 0x5A4430, TIERRA)
    azar = np.random.default_rng(3)
    for i in range(34):
        x, z = azar.uniform(-13, 13), azar.uniform(-13, -2.6)
        y = float(np.clip((-z - 3) / 13, 0, 1) ** 1.3 * 8)
        if i % 2:
            _roca(m, x, y, z, azar.uniform(.3, 1.0), 0x4A3A2C)
        else:
            m.capsula((x, y, z), (x + azar.uniform(-1.8, 1.8), y + azar.uniform(.2, 1.4), z + .6), .16, .10, 0x33261C, MADERA)
    _montes(m, 0x4A5444, 26, -72, 15, 18)
    return m


@lugar("ribera")
def ribera():
    m = Malla()
    m.relieve(lambda x, z: np.where(z > -4, 0, (z + 4) * .3), -60, 60, -8, 45, 30, 50, 0x5E5C36, TIERRA)
    _mar(m, 0x1A4650, -.5, hasta=-5, oleaje=.2)
    _montes(m, 0x3E5238, 10, -56, None, 19, mat=HOJA)
    for i, c in enumerate((0xC9A050, 0xB0563A, 0x5A7E8C, 0xD0BE94, 0x8A5A4A, 0x6A8A5E)):
        _casa(m, -13 + i * 5.2, -.3, -27 - (i % 2) * 2, 4, 2.6, 3.2, c, mat=MADERA)
    for x in (-8.5, 5, 13):
        _arbol(m, x, -.3, -24, 1.2)
    return m


@lugar("ciudad")
def ciudad(seca=False):
    m = Malla()
    _piso(m, 0x9A8248 if seca else 0x55682F, f=lambda x, z: x * 0)
    m.caja(0, -.02, -1, 3.0, .04, 24, 0x9A9284, MURO)
    _montes(m, 0x7A6E62, 28, -88, 30 if seca else 15, 20)
    for i in range(11):
        _torre(m, -23 + i * 4.6, -38 - 4 * (i % 3), 3.4, 8 + 5.5 * abs(S(i * 1.9)) + (9 if i == 6 else 0), 3.4, (0x5A6470, 0x6E6A64, 0x4A5866)[i % 3], i)
    for x, z in ((-4.2, -7), (4.4, -8), (-6.4, -12), (6.8, -13), (-9, -17), (9.6, -18)):
        if seca:
            m.tubo((x, 0, z), (x, 2.6, z), .13, .08, 0x5A4636, MADERA)
            for k in range(5):
                m.capsula((x, 1.5 + .22 * k, z), (x + .9 * S(k * 2.3), 2.7 + .22 * k, z + .5 * C(k * 2.3)), .045, .012, 0x5A4636, MADERA)
        else:
            _arbol(m, x, 0, z, 1.1)
    for s in (-1, 1):
        m.tubo((s * 2.1, 0, -5), (s * 2.1, 3.3, -5), .05, tinte=0x22262C, mat=METAL).bola(s * 2.1, 3.4, -5, .17, tinte=0xFFD9A0, brillo=3.)
    return m


@lugar("ciudad_seca", ambiente={"tinte": (1.15, .95, .62), "bruma": 1.7})
def ciudad_seca():
    return ciudad.__wrapped__(True)


@lugar("embalse_seco", ambiente={"bruma": 1.2})
def embalse_seco():
    m = Malla()
    m.relieve(lambda x, z: np.clip((np.abs(x) - 7) / 12, 0, 1) * 5 + .05 * ruido(x * 2, z * 2), -50, 50, -60, 45, 60, 50, 0xA8885E, TIERRA)
    azar = np.random.default_rng(6)
    p = [(azar.uniform(-7, 7), azar.uniform(-22, 3)) for _ in range(85)]
    for i, (x, z) in enumerate(p):  # grietas
        cerca = sorted(p, key=lambda q: (q[0] - x) ** 2 + (q[1] - z) ** 2)[1:3]
        for a, b in cerca:
            m.capsula((x, .035, z), (a, .035, b), .028, tinte=0x3A2A1C, n=5)
    for i in range(5):  # marcas del agua en la presa
        m.caja(0, 0, -30, 26, 9 - 1.4 * i, 1 + .05 * i, claro(0x8A8478, .06 * i), MURO)
    m.prisma([(-1.5, 0), (1.3, 0), (1.7, .55), (-1.7, .55)], -4.6, 0, -8, 1.0, 0x7A3A2C, MADERA, (0, 24, 9))
    _montes(m, 0x8A6E50, 15, -72, None, 21)
    return m


@lugar("faena")
def faena():
    m = Malla()
    _piso(m, 0xA87C54)
    _montes(m, 0x94694A, 14, -58, None, 22)
    m.caja(4.8, 0, -13, 6, 2.6, 4, 0xC9C4B4, METAL).caja(4.8, 2.6, -13, 6.4, .16, 4.4, 0x5A7FA3, METAL)
    for i in range(3):
        m.caja(3.0 + i * 1.8, 1.1, -10.98, .9, .8, .05, 0xFFC878, LUZ, brillo=1.)
    for sx in (-1, 1):  # torre del pique
        for sz in (-1, 1):
            m.tubo((-5 + sx * 1.6, 0, -14 + sz * 1.6), (-5 + sx * .5, 9, -14 + sz * .5), .13, tinte=0x8A3A2C, mat=METAL)
    for i in range(5):
        w = 1.5 - .22 * i
        for s in (-1, 1):
            m.tubo((-5 - w, .4 + 1.75 * i, -14 + s * w), (-5 + w, 2.1 + 1.75 * i, -14 + s * w), .07, tinte=0x8A3A2C, mat=METAL)
    m.torno(-5, 9.2, -14, [(.9, -.1), (1.15, -.1), (1.15, .1), (.9, .1), (.9, -.1)], 0x2E3036, METAL, giro=(90, 0, 0))
    m.torno(8.5, 0, -22, [(6, 0), (0, 4.6)], 0x8A6040, TIERRA)
    return m


@lugar("estadio", ambiente={"cielo": (.004, .008, .022), "horizonte": (.02, .035, .07), "estrellas": .5, "nubes": .1, "densidad": .008, "niebla": (.03, .045, .07)},
       luces=(((-6, 7, 4), (.9, 1., 1.15), 5.), ((6, 7, 3), (.9, 1., 1.15), 5.)))
def estadio():
    m, azar = Malla(), np.random.default_rng(9)
    m.relieve(lambda x, z: x * 0, -60, 60, -32, 45, 2, 2, 0x3E7034, TIERRA)
    for i in range(7):
        m.caja(0, -.03, 6 - i * 5.6, 90, .035, 2.8, 0x4A8040, TIERRA)
    for x0, z0, x1, z1 in ((-14, -20, 14, -20), (-7, -14.5, 7, -14.5), (-7, -20, -7, -14.5), (7, -20, 7, -14.5), (-20, -6, 20, -6)):
        m.capsula((x0, .02, z0), (x1, .02, z1), .06, tinte=0xE8E8E0, n=5)
    for i in range(9):  # gradas y público
        m.caja(0, 0, -25 - i * 1.3, 74, 1.2 + i * 1.15, 1.3, 0x3A4048, MURO)
        for x in np.arange(-20, 20, .85):
            if azar.random() < .86:
                m.bola(x + azar.uniform(-.2, .2), 1.75 + i * 1.15, -25 - i * 1.3, .30, .50, .26, (0xC8302B, 0xE9E5DA, 0x2C4A9C, 0xA8322A, 0xD8B48C)[azar.integers(5)], n=6)
    for x in (-17, 17):
        m.tubo((x, 0, -36), (x, 19, -36), .4, .28, 0x5A6068, METAL)
        for i in range(8):
            m.caja(x - 2.1 + 1.4 * (i % 4), 18.4 + 1.3 * (i // 4), -35.6, 1.1, 1.0, .3, 0xF4F8FF, LUZ, brillo=6.)
    return m


@lugar("salitrera")
def salitrera():
    m = Malla()
    _piso(m, 0xB08A62)
    _montes(m, 0x9A7450, 8, -62, None, 23)
    for x, h in ((-6.5, 11), (-3.8, 13), (5.8, 10)):
        m.tubo((x, 0, -22), (x, h, -22), .62, .42, 0x6A3E30, LADRILLO).torno(x, h, -22, [(.42, -.4), (.52, -.3), (.52, 0), (.36, 0)], 0x2E2220, LADRILLO)
    m.caja(-4.6, 0, -19, 9, 4.2, 5, 0x8A5A44, METAL).prisma([(-3, 0), (3, 0), (0, 1.5)], -4.6, 4.2, -19, 9.6, 0x4A4440, METAL, (0, 90, 0))
    for i in range(5):
        m.caja(-8.2 + i * 1.8, 1.4, -16.45, .8, 1.1, .06, 0xFFA84A, LUZ, brillo=.9)
    for i in range(4):
        _casa(m, 5.6 + 4.1 * i, 0, -13 - i * 1.8, 3.6, 2.2, 3, 0xA08A70, 0x6A5A4E, -8, 1, mat=METAL)
    m.torno(12, 0, -34, [(13, 0), (8, 5.4), (0, 5.8)], 0x8A6A4C, TIERRA)
    for s in (-.35, .35):  # vía del tren
        m.caja(-3.4 + s, .06, -8, .07, .08, 24, 0x5A5450, METAL)
    for i in range(20):
        m.caja(-3.4, 0, -19 + i * 1.2, 1.3, .06, .24, 0x3E2C20, MADERA)
    return m


@lugar("pueblo_ceniza", ambiente={"bruma": 1.3, "tinte": (.72, .70, .72)}, luces=(((0, 9, -34), FUEGO, 6.),), humo=(((0, 25, -66), 15.), ((3, 31, -68), 17.)))
def pueblo_ceniza():
    m = Malla()
    _piso(m, 0x8A8884, NIEVE, f=lambda x, z: ruido(x * .3, z * .3, 4) * .7)
    for i, c in enumerate((0x7A5A4A, 0x6A7278, 0x8A7450, 0x5E6A5A)):
        for s in (-1, 1):
            _casa(m, s * (5.2 + 1.6 * i), 0, -6.5 - 5.5 * i, 3.8, 2.5, 3.4, c, 0x9A9894, -s * 28, mat=MADERA, luz=i % 2 == 0)
    m.torno(0, -2, -68, curva([(34, 0), (22, 8), (11, 17), (4.5, 23.5)]), 0x4A4644, TIERRA, n=40).torno(0, 21.3, -68, [(4.5, 0), (0, -.6)], 0xFF5A18, brillo=3.)
    return m


# ---------- Interiores ----------

def _cuarto(m, muro, piso, piso_mat=MADERA, friso=None, techo=0x8A7A60, w=3.6, h=3.0, fondo=-3.6, muro_mat=MURO):
    m.relieve(lambda x, z: x * 0, -w, w, fondo, 14, 2, 2, piso, piso_mat)
    m.caja(0, 0, fondo - .1, 2 * w + .4, h, .2, muro, muro_mat).caja(0, h, 5, 2 * w + .4, .12, 18, techo, MURO)
    for s in (-1, 1):
        m.caja(s * (w + .1), 0, 5, .2, h, 17.8, muro, muro_mat)
        if friso:
            m.caja(s * (w - .01), 0, 5, .06, 1.0, 17.8, friso, BARNIZ)
    if friso:
        m.caja(0, 0, fondo + .02, 2 * w, 1.0, .06, friso, BARNIZ).caja(0, 1.0, fondo + .04, 2 * w, .06, .10, oscuro(friso, .2), BARNIZ)
    m.caja(0, 0, fondo + .05, 2 * w, .12, .08, oscuro(friso or muro, .35), BARNIZ)


def _ventana(m, x, y, w=1.1, h=1.35, fondo=-3.58, marco=0x4A2C18, vidrio=0x2C5AA8, brillo=.42):
    m.caja(x, y, fondo, w + .18, h + .18, .08, marco, BARNIZ).caja(x, y + .09, fondo + .035, w, h, .05, vidrio, LUZ, brillo=brillo)
    m.caja(x, y + .09, fondo + .05, .055, h, .06, marco, BARNIZ).caja(x, y + .06 + h / 2, fondo + .05, w, .055, .06, marco, BARNIZ)


def _lampara(m, x, y, z, tinte=0x2A3A34):
    m.tubo((x, 3.0, z), (x, y + .22, z), .012, tinte=0x15110E, n=5).torno(x, y, z, curva([(.27, 0), (.20, .11), (.05, .20), (.02, .24)]), tinte, METAL)
    m.bola(x, y + .02, z, .07, tinte=0xFFD9A0, brillo=7.)


def _cuadro(m, x, y, w, h, tinte, fondo=-3.56, marco=0x8A6A30):
    m.caja(x, y, fondo, w + .12, h + .12, .05, marco, BARNIZ).caja(x, y + .06, fondo + .02, w, h, .04, tinte, TELA)


@lugar("oficina", interior=(.9, 2.72, 1.9))
def oficina():
    m = Malla()
    _cuarto(m, 0x8E8256, 0x6E4A2C, friso=0x4A2A16)
    _ventana(m, 1.35, 1.15)
    m.caja(-2.2, 0, -3.3, 1.7, 2.5, .45, 0x4A2A16, BARNIZ)
    azar = np.random.default_rng(1)
    for i in range(4):
        x = -2.95
        while x < -1.5:
            w, h = azar.uniform(.05, .11), azar.uniform(.32, .46)
            m.caja(x, .22 + i * .58, -3.06, w, h, .10, (0x7A2A22, 0x2A4A3A, 0x2A3A5A, 0x8A6A30, 0x5A3A22)[azar.integers(5)], TELA)
            x += w + .012
    m.caja(-.35, 0, -2.6, 1.7, .78, .8, 0x5A3218, BARNIZ).caja(-.35, .78, -2.6, 1.9, .05, .95, 0x6E3E1E, BARNIZ)
    m.caja(-.6, .83, -2.5, .30, .015, .22, 0xE9DDBB, TELA).torno(.25, .83, -2.7, [(.09, 0), (.02, .03), (.02, .26)], 0xB08A3C, METAL).torno(.25, 1.06, -2.7, [(.15, 0), (.06, .13)], 0x2A6A4A, BARNIZ)
    _lampara(m, .9, 2.45, .5 - 1.7)
    return m


@lugar("tienda", interior=(.6, 2.35, 1.9))
def tienda():
    m = Malla()
    m.relieve(lambda x, z: .04 * ruido(x, z), -5, 5, -4, 14, 30, 40, 0x6E5A42, TIERRA)
    for s in (-1, 1):
        _caras(m, *[np.array([p], float) for p in ((s * 3.4, 0, 14), (s * 3.4, 0, -3.6), (0, 3.7, -3.6), (0, 3.7, 14))], 0xA89470, TELA)
    m.placa([(-3.4, 0), (3.4, 0), (0, 3.7)], .05, 0x9A8662, TELA, mover(0, 0, -3.6)).tubo((0, 0, -3.3), (0, 3.7, -3.3), .06, tinte=0x5A3E28, mat=MADERA)
    m.caja(-1.2, .72, -2.5, 1.5, .06, .85, 0x7A5232, MADERA).caja(-1.2, .78, -2.5, .95, .012, .62, 0xD9C48C, TELA)
    for x in (-1.85, -.55):
        for z in (-2.85, -2.15):
            m.tubo((x, 0, z), (x, .74, z), .035, tinte=0x5A3E28, mat=MADERA)
    m.caja(1.7, .0, -2.7, .9, .5, .6, 0x5A4028, MADERA).bola(1.7, .72, -2.6, .05, .08, .05, 0xFFB050, brillo=6.)
    _lampara(m, .5, 2.2, -1.6, 0x2A2A2E)
    return m


@lugar("mina", interior=(.8, 2.4, 1.9), ambiente={"densidad": .05})
def mina():
    m = Malla()
    m.relieve(lambda x, z: .10 * ruido(x, z), -5, 5, -9, 14, 30, 50, 0x4A4038, TIERRA)
    for i in range(9):  # bóveda de roca
        a0, a1 = math.pi * i / 9, math.pi * (i + 1) / 9
        for j in range(18):
            q = lambda a, k: (np.array([[-(3.4 + .45 * S(k * 2.1 + a * 5)) * C(a), (3.1 + .35 * S(k * 1.7 + a * 7)) * S(a) - .05, 14 - k * 1.2]]))
            _caras(m, q(a0, j), q(a0, j + 1), q(a1, j + 1), q(a1, j), 0x5A5048, TIERRA)
    m.caja(0, -.2, -7.4, 8, 4, .3, 0x14110E, TIERRA)
    for z in (-1.6, -4.4):
        for s in (-1, 1):
            m.tubo((s * 2.6, 0, z), (s * 2.4, 2.5, z), .13, tinte=0x5A3E28, mat=MADERA)
        m.capsula((-2.8, 2.5, z), (2.8, 2.5, z), .14, tinte=0x5A3E28, mat=MADERA)
    for s in (-.4, .4):
        m.caja(s, .07, 0, .06, .08, 14, 0x6A645E, METAL)
    for x, z, r in ((-2.4, -2.6, .5), (2.5, -3.2, .6), (-2.0, -5, .7)):
        _roca(m, x, .1, z, r, 0x4A4038)
    m.bola(.6, 2.36, -1.6, .08, tinte=0xFFD9A0, brillo=7.)
    return m


@lugar("sala_control", interior=(.8, 2.72, 1.9), luces=(((0, 1.7, -2.6), (.25, .55, .9), 1.7),))
def sala_control():
    m = Malla()
    _cuarto(m, 0x3E4C58, 0x3A4048, BARNIZ, techo=0x2A323A, muro_mat=MATE)
    azar = np.random.default_rng(5)
    for i in range(6):
        x, y = -2.1 + 1.4 * (i % 3) + .0, 1.15 + .85 * (i // 3)
        m.caja(x, y, -3.45, 1.26, .74, .08, 0x15181C, BARNIZ).caja(x, y + .05, -3.40, 1.14, .62, .02, 0x12304A, LUZ, brillo=1.)
        pts = [(x - .5 + .1 * k, y + .14 + .42 * azar.random(), -3.375) for k in range(11)]
        m.camino(pts, .011, (0x5AE0A0, 0xFFB84A, 0x5AB8FF)[i % 3], brillo=2.4)
    m.caja(0, 0, -2.4, 4.2, .74, .7, 0x4A5662, BARNIZ).caja(0, .74, -2.4, 4.4, .05, .85, 0x2A323A, BARNIZ)
    for i in range(16):
        m.bola(-1.9 + i * .25, .80, -2.15, .022, tinte=(0xFF5A3A, 0x5AE0A0, 0xFFC84A)[i % 3], brillo=3., n=6)
    return m


@lugar("casa_actual", interior=(1.0, 2.6, 1.9))
def casa_actual():
    m = Malla()
    _cuarto(m, 0x9A8A6A, 0x7A5636, techo=0xA89A80)
    _ventana(m, 1.5, 1.05, 1.3, 1.3, marco=0xD8D2C2)
    m.bola(-1.5, .34, -2.7, 1.0, .30, .48, 0x4A6A6E, TELA).bola(-1.5, .72, -3.05, 1.0, .42, .22, 0x4A6A6E, TELA)
    for s in (-1, 1):
        m.bola(-1.5 + s * 1.0, .48, -2.7, .17, .32, .46, 0x40605E, TELA)
    m.bola(-1.9, .72, -2.75, .24, .22, .11, 0xC98A3A, TELA, (0, 0, 16))
    _cuadro(m, -1.5, 1.55, .9, .62, 0x5A7E8C)
    m.torno(.2, 0, -3.1, [(.17, 0), (.21, .34), (0, .34)], 0xB0673E, MATE)
    for i in range(8):
        m.bola(.2 + .22 * S(i * 2.4), .75 + .09 * i, -3.1 + .15 * C(i * 2.4), .15, .20, .05, 0x3E6A3A, HOJA, (0, i * 50, 30 * S(i)), n=9)
    m.relieve(lambda x, z: x * 0 + .012, -1.7, 1.7, -2.0, .8, 2, 2, 0x8A3E32, TELA)
    _lampara(m, .9, 2.35, -1.2, 0xB08A3C)
    return m


@lugar("escuela", interior=(-1.0, 2.72, 1.9))
def escuela():
    m = Malla()
    _cuarto(m, 0xA08C5E, 0x7A5636, friso=0x5E3820)
    m.caja(-.35, 1.10, -3.5, 2.7, 1.25, .06, 0x5A3820, BARNIZ).caja(-.35, 1.16, -3.47, 2.56, 1.13, .04, 0x1E3A2E, MATE)
    for i in range(4):
        m.camino([(-1.4 + .1 * k, 2.02 - .22 * i + .022 * S(k * 2.7 + i), -3.44) for k in range(9 + 3 * (i % 3))], .008, 0xD8DCD0, brillo=.05)
    _ventana(m, 2.3, 1.15, .95)
    for z in (-2.5, -1.3):
        for x in (-2.35, 2.35):
            m.caja(x, .66, z, .95, .05, .45, 0x8A5A32, BARNIZ).caja(x, .38, z + .5, .95, .05, .28, 0x8A5A32, BARNIZ)
            for s in (-1, 1):
                m.tubo((x + s * .4, 0, z), (x + s * .4, .66, z), .022, tinte=0x22242A, mat=METAL).tubo((x + s * .4, 0, z + .5), (x + s * .4, .38, z + .5), .022, tinte=0x22242A, mat=METAL)
    _lampara(m, -.7, 2.45, -1.2)
    return m


@lugar("laboratorio", interior=(-1.0, 2.72, 1.9))
def laboratorio():
    m = Malla()
    _cuarto(m, 0x8AA0A4, 0x9AA4A6, BALDOSA, techo=0xA0A8AA, muro_mat=MATE)
    m.caja(0, 0, -3.0, 6.6, .86, .8, 0xD0D4D2, BARNIZ).caja(0, .86, -3.0, 6.7, .05, .9, 0x2E3A40, BARNIZ).caja(0, 1.75, -3.35, 6.0, .05, .35, 0xB8C0C0, BARNIZ)
    for i in range(13):
        x, c = -2.8 + i * .46, (0x4FB0A0, 0xE0A040, 0x5A8AD0, 0xD0605A)[i % 4]
        m.torno(x, 1.80, -3.3, curva([(.09, 0), (.09, .12), (.035, .2), (.035, .28)]), c, BARNIZ, n=14)
    m.torno(-1.4, .91, -2.9, curva([(.02, 0), (.15, .01), (.10, .16), (.035, .28), (.04, .36)]), 0x4FB0A0, BARNIZ)
    m.caja(1.3, .91, -2.95, .30, .05, .36, 0x22282C, METAL).capsula((1.3, .95, -3.08), (1.3, 1.36, -3.02), .035, tinte=0xE6E8E6, mat=BARNIZ).tubo((1.3, 1.08, -2.92), (1.3, 1.46, -2.86), .036, tinte=0x22282C, mat=METAL)
    m.caja(-.1, .91, -3.0, .62, .42, .05, 0x15181C, BARNIZ).caja(-.1, .94, -2.97, .56, .35, .02, 0x3A9AC8, LUZ, brillo=.8)
    return m


# ---------- Mapa ----------

@lru_cache(1)
def _costa():
    return datos.leer("datos/costa.json")


def encuadre(puntos):
    """Proyección que deja todos los puntos (lat, lon) sobre la mesa: x de -1 a 1 y el norte hacia -z. Devuelve también la escala."""
    lats, lons = [p[0] for p in puntos], [p[1] for p in puntos]
    clat, clon = (min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2
    k = math.cos(math.radians(clat))
    s = min(1.25 / max(9, (max(lons) - min(lons)) * k), 1.35 / max(11, max(lats) - min(lats)))
    return (lambda lat, lon: ((lon - clon) * k * s, -(lat - clat) * s)), s


_LADO = 2.6  # media medida del mapa


@lru_cache(2)
def _relieve(puntos):
    """Maqueta de madera y tierra con las costas reales (Natural Earth, dominio público). Sin fronteras, porque cambian con la época."""
    import skia

    from .dibujo import lienzo, pixeles
    proy, escala = encuadre(puntos)
    n = 520
    s = lienzo(n, n)
    c = s.getCanvas()
    c.clear(0xFF000000)
    hielo = []
    for anillo in _costa():
        pts = np.array([proy(lat, lon) for lon, lat in anillo])
        if (pts.max(0) > -_LADO).all() and (pts.min(0) < _LADO).all():
            camino = skia.Path()
            camino.addPoly([skia.Point(*((p / _LADO + 1) * n / 2)) for p in pts], True)
            helado = max(lat for _, lat in anillo) < -60
            c.drawPath(camino, skia.Paint(Color=skia.Color(255, 255 if helado else 0, 0), AntiAlias=True))
            hielo.append(helado)
    img = pixeles(s).astype(float) / 255
    tierra, blanco = img[..., 0], img[..., 1]
    q = tierra.copy()
    for _ in range(5):  # la orilla baja suave hacia el agua
        q = (q + np.roll(q, 1, 0) + np.roll(q, -1, 0) + np.roll(q, 1, 1) + np.roll(q, -1, 1)) / 5
    busca = lambda a, x, z: a[np.clip(((z / _LADO + 1) * n / 2).astype(int), 0, n - 1), np.clip(((x / _LADO + 1) * n / 2).astype(int), 0, n - 1)]
    m = Malla()

    def alto(x, z):
        k = busca(q, x, z)
        return -.012 + k * .040 + np.clip(k - .75, 0, 1) * 4 * .050 * (1 - np.abs(2 * ruido(x * 5 + 40, z * 5 + 40, 12, 4) - 1)) ** 2

    def pinta(x, y, z):
        v = np.clip(ruido(x * 7 + 40, z * 7 + 40, 3), 0, 1)[:, None]
        a = np.array(color(0x5E6A48)) * (1 - v) + np.array(color(0x9A8260)) * v
        b = busca(blanco, x, z)[:, None]
        return a * (1 - b) + np.array(color(0xE6EEF2)) * b
    m.relieve(alto, -_LADO, _LADO, -_LADO, _LADO, 190, 190, pinta, MATE)
    m.relieve(lambda x, z: .004 * ruido(x * 9, z * 9, 2), -_LADO, _LADO, -_LADO, _LADO, 40, 40, 0x1F5568, MURO)
    for a in (-1, 1):
        m.caja(a * (_LADO + .06), -.1, 0, .14, .19, 2 * _LADO + .26, 0x5A3218, BARNIZ).caja(0, -.1, a * (_LADO + .06), 2 * _LADO + .26, .19, .14, 0x5A3218, BARNIZ)
    return m


@lru_cache(32)
def _tramo_ruta(a, b, hasta):
    """Cordel encendido entre dos sitios, dibujado hasta una fracción del camino."""
    m, n = Malla(), max(2, int(24 * hasta))
    largo = math.hypot(b[0] - a[0], b[1] - a[1])
    f = lambda w: (a[0] + (b[0] - a[0]) * w, .075 + .16 * largo * S(math.pi * w), a[1] + (b[1] - a[1]) * w)
    return m.camino([f(hasta * i / n) for i in range(n + 1)], .013, 0xFF7A28, LUZ, 1.7)


@lru_cache(1)
def _alfiler():
    return Malla().tubo((0, .03, 0), (0, .15, 0), .005, tinte=0xD9DDE0, mat=METAL).bola(0, .17, 0, .034, tinte=0xE8502A, mat=BARNIZ, brillo=.5)


def mapa(k, puntos, ruta):
    """Maqueta iluminada con la ruta que avanza según `k`. Devuelve (piezas [(malla, matriz)], rótulos [(nombre, punto 3D, aparición)])."""
    usados = tuple(tuple(puntos[r]) for r in ruta) or tuple(tuple(p) for p in puntos.values())
    proy, _ = encuadre(usados)
    piezas, rotulos = [(_relieve(usados), np.eye(4))], []
    sitios = [proy(*puntos[r]) for r in ruta]
    tramos = max(1, len(sitios) - 1)
    for n, (a, b) in enumerate(zip(sitios, sitios[1:])):
        q = min(1., max(0., k * 1.25 * tramos - n))
        if q > .02:
            piezas.append((_tramo_ruta(a, b, round(q * 24) / 24 or 1 / 24), np.eye(4)))
    for n, (nombre, (x, z)) in enumerate(zip(ruta, sitios)):
        s = min(1., max(0., (k * 1.25 * tramos - n + .85) * 3))
        if s > 0:
            piezas.append((_alfiler(), mover(x, .25 * (1 - s) ** 2, z)))
            rotulos.append((nombre, (x, .19, z), s))
    return piezas, rotulos


LUGARES["mapa"] = Lugar(interior=(-1.5, 2.9, .3), ambiente={"densidad": .03, "nubes": 0.})


# ---------- Clima ----------

def _azar(n, semilla):
    return np.random.default_rng(semilla).random((n, 4))


def _copos(t, n, viento, semilla=1, cam=(0, 1.4, 4)):
    r = _azar(n, semilla)
    v = .6 + .8 * r[:, 3]
    x = (r[:, 0] * 12 + viento * v * t) % 12 - 6 + cam[0]
    y = (r[:, 1] * 8 - 1.5 * v * t) % 8 - 1
    z = r[:, 2] * 10 - 7 + cam[2] - 3.5
    return _granos(x, y, z, .030 + .035 * r[:, 3], (.75, .82, .9), .75)


def _granos(x, y, z, tam, tinte, a):
    n = len(x)
    return np.stack([x, y, z, np.broadcast_to(tam, n), *(np.full(n, c) for c in tinte), np.broadcast_to(a, n)], 1).astype("f4")


def _lluvia(t, cam=(0, 1.4, 4)):
    r = _azar(260, 3)
    v = 9 + 3 * r[:, 3]
    x, y, z = r[:, 0] * 9 - 4.5 + cam[0], (r[:, 1] * 8 - v * t) % 8 - 1, r[:, 2] * 7 - 4 + cam[2] - 3
    return np.concatenate([_granos(x + .004 * i, y + .035 * i, z, .017, (.45, .52, .62), .34) for i in range(8)])


def _nube(t, tinte, a, n=16, alto=2.4, tam=3.0, semilla=5):
    r = _azar(n, semilla)
    x = (r[:, 0] * 14 + .35 * t) % 14 - 7
    return _granos(x, r[:, 1] * alto + .2 * np.sin(t * .5 + r[:, 3] * 9), r[:, 2] * -7 - .6, tam * (.7 + r[:, 3]), tinte, a)


CLIMAS = {  # (t, ambiente, cámara) -> partículas
    "despejado": lambda t, amb, cam: np.zeros((0, 8), "f4"),
    "nieve": lambda t, amb, cam: _copos(t, 240, .5, cam=cam),
    "ventisca": lambda t, amb, cam: np.concatenate([_nube(t * 4, tuple(.5 * x + .5 * y for x, y in zip(amb.niebla, amb.horizonte)), .16, 14, tam=5.5), _copos(t, 620, 5.5, cam=cam)]),
    "lluvia": lambda t, amb, cam: _lluvia(t, cam),
    "humo": lambda t, amb, cam: _nube(t, tuple(.10 + .35 * x for x in amb.niebla), .26),
    "polvo": lambda t, amb, cam: _nube(t * 1.6, tuple(.8 * x + y for x, y in zip(amb.niebla, (.05, .03, .01))), .24),
}


def llamas(t, sitio, tam, semilla=0):
    """Fuego hecho de brasas que suben y se apagan."""
    r = _azar(46, 11 + semilla)
    vida = (r[:, 3] + t * (.9 + .5 * r[:, 2])) % 1
    x = sitio[0] + (r[:, 0] - .5) * tam * .9 * (1 - vida * .8) + .05 * tam * np.sin(t * 7 + r[:, 1] * 20)
    y = sitio[1] + vida * tam * 1.7
    z = sitio[2] + (r[:, 1] - .5) * tam * .5
    k = (1 - vida)[:, None]
    g = _granos(x, y, z, tam * (.62 * (1 - vida) + .06), (0, 0, 0), .55 * (1 - vida))
    g[:, 4:7] = np.array([3.0, .75, .10]) * (.4 + k) + np.array([1.2, 1.0, .35]) * k ** 3
    c = _azar(9, 31 + semilla)  # chispas
    w = (c[:, 3] + t * .35) % 1
    chispas = _granos(sitio[0] + (c[:, 0] - .5) * tam + .3 * tam * np.sin(t * 2 + c[:, 1] * 9), sitio[1] + w * tam * 4, sitio[2] + (c[:, 2] - .5) * tam, .020, (6., 2.2, .5), 1 - w)
    return np.concatenate([g, chispas])


def humareda(t, sitio, tam, amb, semilla=0):
    r = _azar(18, 51 + semilla)
    vida = (r[:, 3] + t * .13) % 1
    x = sitio[0] + (r[:, 0] - .5) * tam * .4 - vida * tam * 1.5
    tinte = tuple(.35 * a + .06 * b + .02 for a, b in zip(amb.niebla, amb.sol))
    return _granos(x, sitio[1] + vida * tam * 2.4, np.full(18, float(sitio[2])), tam * (.35 + 1.1 * vida), tinte, .42 * np.minimum(vida * 6, 1) * (1 - vida))


def polvo_en_la_luz(t):
    """Motas que flotan bajo la lámpara."""
    r = _azar(46, 21)
    return _granos(r[:, 0] * 5 - 2.5 + .1 * np.sin(t * .4 + r[:, 3] * 9), (r[:, 1] * 2.6 + .03 * t) % 2.6 + .1, r[:, 2] * 4.5 - 2.4, .009 + .008 * r[:, 3], (.55, .42, .26), .32)


# ---------- Qué cabe en cada lugar ----------

_BAJO_TECHO = {"cajas", "barriles", "bandera_chile", "banca"}
_INTERIORES = {"oficina": _BAJO_TECHO, "tienda": _BAJO_TECHO, "sala_control": _BAJO_TECHO, "casa_actual": _BAJO_TECHO, "escuela": _BAJO_TECHO, "laboratorio": _BAJO_TECHO,
               "mina": _BAJO_TECHO | {"capsula"}, "cubierta": _BAJO_TECHO | {"canon"}}
_SOLO_EN = {"arco": {"estadio"}, "desaladora": {"costa"}, "botes_refugio": {"isla_helada", "costa"}}


def admite(lugar, objeto):
    """¿Puede verse este objeto en este lugar? Evita un caballo en una oficina o un barco en el campo."""
    capa = OBJETOS[objeto].capa
    return (capa in ("agua", "suelo") and getattr(LUGARES[lugar], capa) is not None
            and objeto in _INTERIORES.get(lugar, {objeto}) and lugar in _SOLO_EN.get(objeto, {lugar}))
