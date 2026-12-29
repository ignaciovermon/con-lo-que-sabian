"""Barcos, animales, máquinas y objetos. Todos se dibujan con la base centrada en (0, 0)."""
import math
import random
from typing import Callable, NamedTuple

from .dibujo import LINEA, ancho_texto, bloque, caja, camino, circulo, claro, elipse, en, forma, linea, oscuro, poli, relleno, resplandor, texto, trazo


class Objeto(NamedTuple):
    dibujar: Callable
    ancho: int
    capa: str  # agua: flota; suelo: detrás de los personajes; icono: solo en viñetas; mano: también se puede llevar


OBJETOS = {}


def objeto(nombre, ancho, capa):
    def registrar(f):
        OBJETOS[nombre] = Objeto(f, ancho, capa)
        return f
    return registrar


# ---------- Barcos ----------

def _mecer(c, t, f=1.):
    return en(c, 0, 7 * math.sin(t * 1.5), 1, 1.8 * f * math.sin(t * 1.1))


def _humo(c, x, y, t, tam=1.):
    for i in range(9):
        k = (t * .32 + i / 9) % 1
        relleno(c, circulo(x - 250 * k * tam + 10 * math.sin(i * 3 + t), y - 210 * k * tam, (26 + 62 * k) * tam), 0x3A3A40, int(150 * (1 - k)))


def _mastil(c, x, base, alto, verga=0):
    linea(c, [(x, base), (x, base - alto)], 15)
    linea(c, [(x, base), (x, base - alto)], 6, 0x8A5A33)
    if verga:
        linea(c, [(x - verga, base - alto * .82), (x + verga, base - alto * .82)], 8)


def _vela(c, x, y, ancho, alto, viento, color=0xF1E8D2, cruz=False):
    b = 26 + 8 * viento
    poli(c, [(x - ancho / 2, y), (x + ancho / 2, y), (x + ancho / 2 + b, y + alto / 2), (x + ancho / 2 + 6, y + alto), (x - ancho / 2 + 6, y + alto), (x - ancho / 2 + b, y + alto / 2)], color, 8, False,
         camino([(x - ancho, y), (x - ancho * .28, y), (x - ancho * .2 + b, y + alto / 2), (x - ancho * .28, y + alto), (x - ancho, y + alto)]))
    if cruz:
        linea(c, [(x + b * .7, y + alto * .18), (x + b * .7, y + alto * .82)], 17, 0xB5352C)
        linea(c, [(x + b * .7 - alto * .26, y + alto * .5), (x + b * .7 + alto * .26, y + alto * .5)], 17, 0xB5352C)


@objeto("vapor", 830, "agua")
def vapor(c, t, nombre="", bandera="bandera_chile"):
    """Barco pequeño a vapor, con una chimenea y dos palos."""
    with _mecer(c, t):
        _humo(c, 20, -330, t)
        for xm, hm in ((-190, 300), (190, 340)):
            _mastil(c, xm, -90, hm, 60)
        for a, b in (((-190, -370), (-370, -110)), ((-190, -370), (190, -410)), ((190, -410), (395, -130)), ((-190, -300), (-90, -95)), ((190, -330), (90, -95))):
            linea(c, [a, b], 3)
        forma(c, caja(-125, -170, 260, 90, 6), 0xE8DFC9, 8, caja(-130, -110, 270, 40))
        bloque(c, 40, -245, 110, 85, 0xC99A5B, 8, 6)
        for xv in (62, 100):
            bloque(c, xv, -228, 28, 34, 0xF7E39A, 5, 3)
        poli(c, [(-34, -170), (-28, -330), (34, -330), (30, -170)], 0xD8A72C, 8, sombra=caja(-40, -340, 28, 180))
        relleno(c, caja(-28, -330, 62, 34), 0x15151A)
        for i in range(4):
            elipse(c, -92 + i * 38, -118, 11, 0x24344F, 5)
        poli(c, [(-400, -130), (-380, -95), (330, -90), (420, -140), (365, 60), (-340, 60)], 0x23262E, 9, sombra=caja(-410, 5, 850, 80))
        linea(c, [(-384, -78), (392, -78)], 8, 0xE9E2D0)
        if nombre:
            texto(c, nombre, 215, -22, min(46, 46 * 250 / max(1, ancho_texto(nombre, 46))), 0xE9E2D0, borde=0)
        if bandera:
            linea(c, [(-388, -130), (-405, -215)], 6)
            with en(c, -405, -215, .55, 0, -.55):
                pano(c, t)


@objeto("nao", 760, "agua")
def nao(c, t, nombre="", bandera=None):
    """Nao del siglo XVI, con tres palos y velas cuadras."""
    v = math.sin(t * 1.3)
    with _mecer(c, t):
        for x, h in ((-235, 330), (0, 520), (215, 390)):
            _mastil(c, x, -100, h)
        linea(c, [(300, -150), (430, -290)], 13)
        _vela(c, 0, -580, 170, 120, v)
        _vela(c, 0, -440, 280, 230, v, cruz=True)
        _vela(c, 215, -440, 190, 190, v)
        poli(c, [(-235, -420), (-130, -190), (-300, -170)], 0xF1E8D2, 8)
        for i, (x, y) in enumerate(((0, -620), (215, -490), (-235, -430))):
            o = 8 * math.sin(t * 7 + i)
            poli(c, [(x, y), (x + 70, y + 12 + o), (x, y + 24)], 0xB5352C, 5)
        poli(c, [(-370, -240), (-200, -240), (-190, -120), (210, -120), (235, -210), (350, -210), (300, 60), (-290, 60)], 0x7A5233, 9,
             sombra=caja(-390, -10, 800, 90))
        for y in (-85, -40):
            linea(c, [(-335, y), (320, y)], 6, 0x54391F)
        for x in (-330, -285, -240):
            bloque(c, x, -205, 26, 32, 0xF7E39A, 5)
        for x in range(-150, 200, 85):
            bloque(c, x, -78, 34, 30, 0x2A1C14, 5)


@objeto("goleta", 760, "agua")
def goleta(c, t, nombre="", bandera="bandera_chile"):
    """Goleta de madera con velas y chimenea, como las de 1879."""
    v = math.sin(t * 1.4)
    with _mecer(c, t):
        _humo(c, -10, -290, t, .8)
        for x, h in ((-150, 430), (150, 470)):
            _mastil(c, x, -90, h, 70)
        linea(c, [(330, -110), (450, -175)], 12)
        poli(c, [(-140, -480), (-60 + 12 * v, -330), (-50, -150), (-300, -150)], 0xEFE6CF, 8, sombra=camino([(-320, -160), (-150, -480), (-190, -150)]))
        poli(c, [(160, -520), (240 + 12 * v, -330), (250, -150), (60, -150)], 0xEFE6CF, 8, sombra=camino([(40, -150), (150, -520), (110, -150)]))
        poli(c, [(170, -500), (430, -170), (290, -150)], 0xEFE6CF, 7)
        poli(c, [(-30, -120), (-26, -290), (16, -290), (20, -120)], 0x33363D, 8)
        poli(c, [(-350, -140), (-330, -105), (300, -100), (390, -140), (320, 60), (-290, 60)], 0x26282F, 9, sombra=caja(-360, 5, 780, 80))
        linea(c, [(-338, -84), (352, -84)], 16, 0xE9E2D0)
        for x in range(-230, 260, 90):
            bloque(c, x, -92, 26, 22, 0x17130F, 4)
        if bandera:
            linea(c, [(-340, -140), (-370, -250)], 6)
            with en(c, -370, -250, .6, 0, -.6):
                pano(c, t)


@objeto("blindado", 940, "agua")
def blindado(c, t, nombre="", bandera=None):
    """Fragata blindada de casco alto y oscuro."""
    with _mecer(c, t, .5):
        _humo(c, 10, -390, t, 1.2)
        for x, h in ((-270, 420), (-30, 480), (230, 430)):
            _mastil(c, x, -130, h, 90)
        for a, b in (((-270, -540), (-450, -150)), ((-270, -540), (-30, -600)), ((-30, -600), (230, -550)), ((230, -550), (460, -160))):
            linea(c, [a, b], 3)
        poli(c, [(-20, -170), (-14, -390), (56, -390), (62, -170)], 0x2B2D34, 8, sombra=caja(-30, -400, 30, 240))
        bloque(c, -200, -205, 130, 60, 0x5B5F68, 8, 6)
        poli(c, [(-450, -175), (-430, -140), (420, -140), (470, -175), (450, -40), (500, 30), (400, 70), (-400, 70)], 0x34373F, 10,
             sombra=caja(-460, 0, 980, 90))
        linea(c, [(-436, -100), (446, -100)], 8, 0x9A2E28)
        for x in range(-330, 360, 95):
            bloque(c, x, -78, 38, 34, 0x17130F, 5)
            linea(c, [(x + 19, -62), (x + 19, -46)], 13, 0x6B6F78)


@objeto("carguero", 930, "agua")
def carguero(c, t, nombre="", bandera=None):
    """Barco de carga de los años treinta."""
    with _mecer(c, t, .5):
        _humo(c, -20, -430, t, 1.1)
        for x in (-300, 280):
            _mastil(c, x, -130, 330)
            linea(c, [(x, -380), (x + 120, -200)], 9)
        bloque(c, -150, -250, 290, 115, 0xE8DFC9, 8, 4, caja(-160, -180, 310, 50))
        bloque(c, -100, -325, 190, 80, 0xF1ECDF, 8, 4)
        for i in range(5):
            bloque(c, -84 + i * 36, -305, 22, 30, 0x35506A, 4)
        poli(c, [(-52, -325), (-46, -440), (32, -440), (38, -325)], 0x2B2D34, 8)
        relleno(c, caja(-47, -415, 80, 32), 0xB5352C)
        poli(c, [(-450, -190), (-420, -135), (380, -135), (470, -200), (410, 70), (-400, 70)], 0x2B3038, 10, sombra=caja(-460, 0, 960, 90))
        relleno(c, camino([(-406, 32), (418, 32), (410, 66), (-400, 66)]), 0x8C2F2B)
        for i in range(9):
            elipse(c, -300 + i * 72, -70, 12, 0xF7E39A, 5)
        r = random.Random(7)
        for i in range(17):  # gente en cubierta
            x = -395 + i * 47
            if -165 < x < 150:
                continue
            bloque(c, x - 11, -168, 22, 36, r.choice((0x7A6A55, 0x4A5B70, 0x7C3F46, 0x5E6B4E)), 4, 6)
            elipse(c, x, -180, 11, r.choice((0xE2A77C, 0xD89B72, 0xEDBB95)), 4)
        if nombre:
            texto(c, nombre, 290, -98, min(42, 42 * 230 / max(1, ancho_texto(nombre, 42))), 0xE9E2D0, borde=0)


# ---------- Banderas ----------

def _onda(t, y0, i0=0, i1=4):
    return [(i * 60, y0 + 5 * math.sin(t * 6 + i) * i / 2) for i in range(i0, i1)]


def pano(c, t):
    """Bandera de Chile, 180 por 120, con el asta en x = 0."""
    poli(c, _onda(t, 0) + _onda(t, 60)[::-1], 0xF5F1E8, 0)
    poli(c, _onda(t, 60) + _onda(t, 120)[::-1], 0xC8302B, 0)
    poli(c, _onda(t, 0)[:2] + _onda(t, 60)[:2][::-1], 0x21468B, 0)
    e = [(30 + (20 if k % 2 == 0 else 8) * math.sin(k * math.pi / 5), 31 - (20 if k % 2 == 0 else 8) * math.cos(k * math.pi / 5)) for k in range(10)]
    relleno(c, camino(e), 0xFFFFFF)
    trazo(c, camino(_onda(t, 0) + _onda(t, 120)[::-1]), 8)


@objeto("bandera_chile", 260, "suelo")
def bandera_chile(c, t, **_):
    linea(c, [(-110, 0), (-110, -560)], 18)
    linea(c, [(-110, -4), (-110, -556)], 8, 0xB08A5A)
    with en(c, -106, -550, 1.25):
        pano(c, t)


# ---------- Animales ----------

@objeto("caballo", 520, "suelo")
def caballo(c, t, color=0x7A4A2C, **_):
    b = 4 * math.sin(t * 2.2)
    for x, d in ((-150, 0), (-105, 10), (110, 5), (155, -4)):
        poli(c, [(x - 24, -210), (x + 24, -210), (x + 15 + d, -30), (x - 13 + d, -30)], oscuro(color, .25 if d else 0), 8)
        poli(c, [(x - 18 + d, -34), (x + 20 + d, -34), (x + 24 + d, 0), (x - 20 + d, 0)], 0x17130F, 6)
    poli(c, [(-190, -330), (-245, -260), (-235 + b * 3, -110), (-205, -190)], 0x2A1C14, 8, True)
    poli(c, [(-215, -300), (-120, -365), (60, -345), (190, -370), (205, -250), (120, -180), (-150, -180), (-215, -220)], color, 9, True,
         caja(-260, -225, 520, 70))
    poli(c, [(110, -330), (170, -460 + b), (215, -545 + b), (262, -555 + b), (335, -455 + b), (305, -418 + b), (245, -455 + b), (215, -300)], color, 9, True)
    poli(c, [(204, -538 + b), (212, -590 + b), (240, -545 + b)], color, 7)
    poli(c, [(120, -350), (150, -470 + b), (205, -560 + b), (190, -470 + b), (160, -350)], 0x2A1C14, 7, True)
    elipse(c, 256, -500 + b, 8, 0x17130F, 0)
    poli(c, [(-70, -362), (55, -352), (60, -265), (-70, -265)], 0xB5352C, 7)
    poli(c, [(-60, -372), (0, -350), (55, -372), (40, -318), (-45, -318)], 0x54391F, 7)


@objeto("mula", 460, "suelo")
def mula(c, t, **_):
    b = 4 * math.sin(t * 2.4)
    for x, d in ((-125, 0), (-85, 8), (85, 4), (125, -4)):
        poli(c, [(x - 20, -180), (x + 20, -180), (x + 13 + d, 0), (x - 12 + d, 0)], oscuro(0x6E5C4A, .25 if d else 0), 8)
    poli(c, [(-180, -250), (-100, -305), (60, -295), (160, -310), (175, -220), (100, -155), (-125, -155), (-180, -190)], 0x6E5C4A, 9, True, caja(-220, -190, 440, 60))
    poli(c, [(95, -280), (150, -385 + b), (190, -440 + b), (232, -440 + b), (285, -355 + b), (258, -325 + b), (205, -360 + b), (180, -250)], 0x6E5C4A, 9, True)
    for x in (184, 212):
        poli(c, [(x, -430 + b), (x - 14, -520 + b), (x + 22, -440 + b)], 0x6E5C4A, 7)
    elipse(c, 226, -392 + b, 7, 0x17130F, 0)
    for x in (-110, 0):
        bloque(c, x, -330, 100, 130, 0xB9A581, 8, 16, caja(x, -240, 100, 60))
        linea(c, [(x + 50, -330), (x + 50, -200)], 7, 0x6E4F33)


@objeto("llama", 330, "suelo")
def llama(c, t, **_):
    b = 4 * math.sin(t * 2)
    for x in (-85, -50, 55, 90):
        poli(c, [(x - 15, -170), (x + 15, -170), (x + 10, 0), (x - 10, 0)], 0xCDB48C, 7)
    poli(c, [(-140, -240), (-60, -290), (60, -275), (125, -280), (125, -170), (50, -135), (-100, -140), (-145, -180)], 0xE3CFA9, 9, True)
    poli(c, [(70, -250), (92, -420 + b), (100, -470 + b), (150, -470 + b), (190, -430 + b), (180, -405 + b), (140, -405 + b), (125, -230)], 0xE3CFA9, 9, True)
    for x in (104, 130):
        poli(c, [(x, -462 + b), (x + 2, -515 + b), (x + 20, -466 + b)], 0xE3CFA9, 6)
    elipse(c, 144, -440 + b, 7, 0x17130F, 0)
    bloque(c, -75, -305, 120, 80, 0xA8452F, 8, 14)
    linea(c, [(-75, -265), (45, -265)], 9, 0xE9C45A)


# ---------- Guerra y campamento ----------

@objeto("canon", 420, "suelo")
def canon(c, t, **_):
    poli(c, [(-200, -20), (-60, -130), (60, -130), (40, -80), (-170, 0)], 0x6E4F33, 8)
    with en(c, 0, -140, 1, -9):
        poli(c, [(-120, -44), (215, -28), (215, 24), (-120, 40)], 0x4A4E57, 9, sombra=caja(-130, 8, 360, 40))
        for x in (-80, 60, 190):
            bloque(c, x, -44, 22, 86, 0x5E636D, 7, 5)
        elipse(c, -132, -2, 18, 0x4A4E57, 7)
    elipse(c, 0, -78, 78, 0x8A5F3B, 9)
    elipse(c, 0, -78, 54, 0x3A2A1E, 6)
    for k in range(4):
        a = k * math.pi / 4
        linea(c, [(-66 * math.cos(a), -78 - 66 * math.sin(a)), (66 * math.cos(a), -78 + 66 * math.sin(a))], 12, 0x8A5F3B)
    elipse(c, 0, -78, 16, 0x4A4E57, 6)


@objeto("barricada", 760, "suelo")
def barricada(c, t, **_):
    r = random.Random(4)
    for fila in range(3):
        for i in range(8 - fila):
            x = -350 + fila * 44 + i * 88
            bloque(c, x, -72 * (fila + 1), 92, 74, r.choice((0xA9825A, 0x9C7650, 0xB58E64)), 8, 10, caja(x, -72 * (fila + 1) + 48, 92, 30))
    for x, g in ((-180, -34), (130, 28)):
        with en(c, x, -170, 1, g):
            bloque(c, -14, -150, 28, 260, 0x6E4F33, 8, 4)


@objeto("fogata", 260, "suelo")
def fogata(c, t, **_):
    resplandor(c, 0, -110, 330, 0xFFB347, 120)
    for g in (-24, 24):
        with en(c, 0, -20, 1, g):
            bloque(c, -115, -16, 230, 34, 0x6E4F33, 8, 12)
    for k, (color, s) in enumerate(((0xE0532A, 1), (0xF79A2E, .7), (0xFFE27A, .4))):
        o = 16 * math.sin(t * 9 + k)
        poli(c, [(-80 * s, -40), (-86 * s, -120 * s - 20), (-24 * s + o, -170 * s - 20), (o * 1.4, -290 * s - 10), (34 * s, -170 * s - 10), (84 * s, -110 * s - 20), (76 * s, -36)], color, 7 if k == 0 else 0, True)


@objeto("carpa", 460, "suelo")
def carpa(c, t, **_):
    poli(c, [(-220, 0), (-20, -310), (60, -310), (230, 0)], 0xD8CBA8, 9, sombra=camino([(60, -320), (250, 10), (90, 10), (20, -310)]))
    poli(c, [(-90, 0), (-20, -300), (40, 0)], 0x4A4036, 8)
    linea(c, [(-20, -305), (-20, -345)], 10)
    linea(c, [(-220, -8), (-250, 6)], 6)


@objeto("explosion", 620, "suelo")
def explosion(c, t, **_):
    k = .86 + .14 * math.sin(t * 13)
    resplandor(c, 0, -240, 460, 0xFFB347, 170)
    for color, r, n in ((0xE0532A, 300, 13), (0xF79A2E, 215, 11), (0xFFE27A, 130, 9)):
        pts = []
        for i in range(n * 2):
            a, q = math.pi * i / n + t * .3, r * k * (1 if i % 2 == 0 else .62)
            pts.append((q * math.cos(a), -240 + q * .8 * math.sin(a)))
        poli(c, pts, color, 9 if r == 300 else 0)


@objeto("fuerte_quemado", 720, "suelo")
def fuerte_quemado(c, t, **_):
    r = random.Random(3)
    for i in range(3):
        k = (t * .18 + i / 3) % 1
        relleno(c, circulo(-120 + 180 * i + 40 * k, -200 - 330 * k, 40 + 90 * k), 0x4A4A50, int(120 * (1 - k)))
    for i in range(15):
        x, h = -345 + i * 48, r.choice((90, 150, 210, 260, 60))
        poli(c, [(x, 0), (x, -h), (x + 12, -h - 26), (x + 26, -h + 8), (x + 42, -h - 14), (x + 42, 0)], r.choice((0x3A2C24, 0x4A372A, 0x2E241E)), 8)
    linea(c, [(-340, -70), (330, -58)], 16, 0x54391F)
    for x in (-210, 40, 250):
        relleno(c, circulo(x, -12, 34, 12), 0xE0632A, 190)


@objeto("ruca", 560, "suelo")
def ruca(c, t, **_):
    poli(c, [(-270, 0), (-230, -190), (-60, -360), (70, -360), (235, -190), (275, 0)], 0xB08F55, 9, True, camino([(60, -400), (300, 20), (80, 20), (10, -380)]))
    r = random.Random(2)
    for _ in range(26):
        x, y = r.uniform(-190, 190), r.uniform(-270, -40)
        linea(c, [(x, y), (x + 10, y + 44)], 5, 0x7C6236)
    poli(c, [(-60, 0), (-60, -130), (0, -165), (60, -130), (60, 0)], 0x2A1F18, 8)


# ---------- Cosas ----------

@objeto("cajas", 330, "suelo")
def cajas(c, t, **_):
    for x, y, s in ((-155, 0, 150), (5, 0, 150), (-78, -150, 140)):
        bloque(c, x, y - s, s, s, 0xA9825A, 8, 4, caja(x + s * .72, y - s, s * .3, s))
        linea(c, [(x + 8, y - 8), (x + s - 8, y - s + 8)], 9, 0x7A5638)
        linea(c, [(x + 6, y - s + 26), (x + s - 6, y - s + 26)], 5, 0x7A5638)


@objeto("barriles", 330, "suelo")
def barriles(c, t, **_):
    for x in (-88, 88):
        poli(c, [(x - 60, 0), (x - 78, -100), (x - 60, -200), (x + 60, -200), (x + 78, -100), (x + 60, 0)], 0x8A5F3B, 9, True, caja(x + 26, -210, 70, 220))
        elipse(c, x, -190, 54, 0x6E4A2C, 7, 14)
        for y in (-150, -50):
            linea(c, [(x - 70, y), (x, y + 10), (x + 70, y)], 12, 0x3A3D45, True)


@objeto("botes_refugio", 660, "suelo")
def botes_refugio(c, t, **_):
    """Refugio bajo botes dados vuelta."""
    poli(c, [(-330, 0), (-300, -110), (-160, -190), (160, -190), (300, -110), (330, 0)], 0x8B6A46, 9, True)
    for k in (-70, -110, -150):
        linea(c, [(-290 - k * .9, k), (290 + k * .9, k)], 5)
    bloque(c, -300, -40, 600, 60, 0x5C6168, 8, 10)
    for i in range(6):
        elipse(c, -250 + i * 100, 6, 38, 0x747A82, 6, 26)


@objeto("tempano", 400, "agua")
def tempano(c, t, semilla=5, **_):
    r, n = random.Random(semilla), 7
    pts = [(-200, 30)] + [(-200 + 400 * (i + .5) / n, -100 - r.random() * 190 * math.sin(math.pi * (i + .5) / n)) for i in range(n)] + [(200, 30)]
    with en(c, 0, 5 * math.sin(t * .9 + semilla)):
        k = r.randrange(2, 5)
        poli(c, pts, 0xDCEBF1, 8, sombra=camino([pts[k], (pts[k][0] + 26, 0), (pts[k][0] - 30, 60), (260, 60), (260, -300)]))
        linea(c, [pts[k], (pts[k][0] + 22, -40)], 5, 0x7FA3B5)


@objeto("bulldozer", 540, "suelo")
def bulldozer(c, t, **_):
    with en(c, 2 * math.sin(t * 22)):
        poli(c, [(-150, -110), (-150, -210), (-20, -230), (-20, -350), (130, -350), (140, -110)], 0xE0A526, 9, sombra=caja(-160, -150, 320, 50))
        bloque(c, 0, -325, 105, 90, 0xA9C4CF, 8, 6)
        bloque(c, -118, -290, 22, 90, 0x3A3D45, 7)
        bloque(c, -190, -120, 350, 120, 0x33363D, 9, 58)
        for i in range(4):
            elipse(c, -132 + i * 78, -60, 34, 0x6B6F78, 7)
        linea(c, [(-120, -90), (-225, -100)], 22)
        linea(c, [(-120, -90), (-225, -100)], 10, 0xE0A526)
        poli(c, [(-225, -190), (-262, -100), (-240, 4), (-205, 4), (-215, -100), (-195, -190)], 0x8F949D, 9, True)


@objeto("perforadora", 420, "suelo")
def perforadora(c, t, **_):
    """Torre de perforación montada en camión."""
    for i in range(3):
        k = (t * .6 + i / 3) % 1
        relleno(c, circulo(95 + 40 * k, -20 - 90 * k, 26 + 46 * k), 0xC9B79C, int(150 * (1 - k)))
    poli(c, [(60, -30), (78, -640), (132, -640), (150, -30)], 0xE4E0D4, 9)
    for k in range(6):
        y = -60 - k * 98
        linea(c, [(68 + k * 2, y), (142 - k * 2, y - 80)], 7)
        linea(c, [(142 - k * 2, y), (68 + k * 2, y - 80)], 7)
    y = -500 + 120 * ((t * .35) % 1)
    bloque(c, 70, y, 70, 60, 0xC8432B, 8, 6)
    linea(c, [(105, y + 60), (105, 0)], 15)
    linea(c, [(105, y + 60), (105, 0)], 6, 0x9AA0A8)
    bloque(c, -200, -140, 240, 80, 0xC8432B, 9, 8)
    bloque(c, -200, -230, 100, 110, 0xF1ECDF, 9, 10)
    bloque(c, -184, -212, 60, 52, 0xA9C4CF, 6, 4)
    for x in (-150, -10):
        elipse(c, x, -42, 42, 0x26282F, 9)
        elipse(c, x, -42, 16, 0x9AA0A8, 5)


@objeto("capsula", 200, "suelo")
def capsula(c, t, **_):
    linea(c, [(0, -560), (0, -1100)], 9)
    poli(c, [(-70, -470), (0, -560), (70, -470)], 0xC8302B, 9)
    bloque(c, -80, -470, 160, 440, 0xF1ECDF, 9, 10)
    relleno(c, caja(-76, -466, 152, 70), 0x21468B)
    relleno(c, caja(-76, -106, 152, 70), 0xC8302B)
    for x in (-46, 0, 46):
        linea(c, [(x, -390), (x, -112)], 9, 0x5E636D)
    for y in (-440, -60):
        for s in (-1, 1):
            elipse(c, s * 86, y, 15, 0x33363D, 6)
    poli(c, [(-70, -30), (70, -30), (40, 0), (-40, 0)], 0x5E636D, 8)


@objeto("camion_aljibe", 640, "suelo")
def camion_aljibe(c, t, **_):
    bloque(c, -300, -270, 410, 190, 0x4F8FB5, 9, 90, caja(-310, -140, 440, 70))
    texto(c, "AGUA", -95, -182, 90, 0xFFFFFF, 10)
    poli(c, [(130, -70), (130, -260), (230, -260), (290, -170), (300, -70)], 0xF1ECDF, 9)
    poli(c, [(158, -236), (222, -236), (262, -168), (158, -168)], 0xA9C4CF, 7)
    bloque(c, -300, -84, 600, 34, 0x33363D, 8)
    for x in (-215, -115, 215):
        elipse(c, x, -44, 44, 0x26282F, 9)
        elipse(c, x, -44, 17, 0x9AA0A8, 5)


@objeto("desaladora", 700, "suelo")
def desaladora(c, t, **_):
    """Planta que quita la sal al agua de mar."""
    bloque(c, -340, -230, 330, 230, 0xD9DEE0, 9, 4, caja(-90, -240, 90, 250))
    for x in (-300, -210, -120):
        bloque(c, x, -180, 56, 60, 0xA9C4CF, 6)
    for x in (70, 180, 290):
        bloque(c, x - 48, -290, 96, 290, 0x5E9CBF, 9, 26, caja(x + 14, -300, 60, 310))
        linea(c, [(x - 46, -200), (x + 46, -200)], 6)
    linea(c, [(-10, -60), (330, -60)], 24)
    linea(c, [(-10, -60), (330, -60)], 12, 0x9AA0A8)


@objeto("banca", 420, "suelo")
def banca(c, t, **_):
    for y in (-230, -185):
        bloque(c, -200, y, 400, 32, 0x9C6B42, 8, 6)
    bloque(c, -205, -125, 410, 34, 0x9C6B42, 8, 6)
    for x in (-160, 150):
        linea(c, [(x, -230), (x, 0)], 18)
        linea(c, [(x, -230), (x, -4)], 7, 0x6B6F78)


@objeto("columpio", 440, "suelo")
def columpio(c, t, **_):
    for x in (-190, 190):
        linea(c, [(x - 26, 0), (x, -440), (x + 26, 0)], 18)
        linea(c, [(x - 26, 0), (x, -440), (x + 26, 0)], 8, 0xD9A441)
    linea(c, [(-200, -440), (200, -440)], 22)
    linea(c, [(-196, -440), (196, -440)], 10, 0xD9A441)
    for x, f in ((-80, 0), (80, 1.2)):
        with en(c, x, -432, 1, 11 * math.sin(t * 1.8 + f)):
            linea(c, [(-34, 0), (-34, 310)], 6)
            linea(c, [(34, 0), (34, 310)], 6)
            bloque(c, -50, 304, 100, 22, 0xB5352C, 7, 5)


@objeto("tronco", 520, "suelo")
def tronco(c, t, **_):
    poli(c, [(-250, -20), (-240, -110), (220, -130), (250, -80), (230, -10)], 0x7A5638, 9, True)
    elipse(c, 228, -72, 32, 0xC9A06C, 8, 56)
    elipse(c, 228, -72, 14, 0x9C7650, 4, 26)
    linea(c, [(-60, -118), (-100, -190)], 24)
    linea(c, [(-60, -118), (-98, -186)], 11, 0x7A5638)


# ---------- Para la mano y para viñetas ----------

@objeto("carta", 130, "mano")
def carta(c, t, **_):
    with en(c, 0, 0, 1, -8):
        poli(c, [(-58, -105), (58, -105), (58, 40), (-58, 40)], 0xF4ECD8, 6)
        for y in (-78, -56, -34, -12):
            linea(c, [(-38, y), (38, y)], 4, 0x6B6257)
        elipse(c, 26, 16, 13, 0xC8302B, 4)


@objeto("espada", 90, "mano")
def espada(c, t, **_):
    poli(c, [(-10, -30), (-9, -300), (0, -335), (9, -300), (10, -30)], 0xD5DBE1, 6)
    bloque(c, -42, -34, 84, 16, 0xE9B949, 6, 6)
    bloque(c, -9, -20, 18, 56, 0x54391F, 6, 5)


@objeto("lanza", 70, "mano")
def lanza(c, t, **_):
    linea(c, [(0, 330), (0, -430)], 19)
    linea(c, [(0, 328), (0, -428)], 9, 0x9C7650)
    poli(c, [(-24, -420), (0, -520), (24, -420), (0, -395)], 0xC3CAD1, 7)
    linea(c, [(-10, -380), (12, -372)], 9, 0xB5352C)


@objeto("pala", 100, "mano")
def pala(c, t, **_):
    linea(c, [(0, -180), (0, 230)], 21)
    linea(c, [(0, -178), (0, 228)], 10, 0xB08A5A)
    poli(c, [(-46, 210), (46, 210), (42, 310), (0, 345), (-42, 310)], 0x9AA0A8, 8)


@objeto("catalejo", 220, "mano")
def catalejo(c, t, **_):
    with en(c, 0, 0, 1, -24):
        bloque(c, -100, -22, 80, 44, 0x6E4F33, 7, 6)
        bloque(c, -26, -28, 74, 56, 0xE9B949, 7, 6)
        bloque(c, 42, -34, 70, 68, 0x6E4F33, 7, 6)


@objeto("farol", 110, "mano")
def farol(c, t, **_):
    resplandor(c, 0, 90, 190 + 8 * math.sin(t * 8), 0xFFD98A, 150)
    trazo(c, circulo(0, 22, 26), 6)
    bloque(c, -42, 44, 84, 96, 0xFFE9A8, 7, 8)
    bloque(c, -50, 34, 100, 18, 0x4A4E57, 6, 5)
    bloque(c, -50, 134, 100, 20, 0x4A4E57, 6, 5)


@objeto("telefono", 130, "mano")
def telefono(c, t, **_):
    """Auricular antiguo."""
    with en(c, 0, 0, 1, -34):
        bloque(c, -52, -14, 104, 28, 0x26282F, 6, 12)
        for x in (-56, 24):
            bloque(c, x, -10, 34, 46, 0x26282F, 6, 10)


@objeto("vaso", 80, "mano")
def vaso(c, t, **_):
    poli(c, [(-36, -90), (36, -90), (28, 20), (-28, 20)], 0xE4F1F5, 6)
    poli(c, [(-31, -40), (31, -40), (26, 14), (-26, 14)], 0x4FA3CC, 0)


@objeto("radio", 180, "icono")
def radio(c, t, **_):
    linea(c, [(58, -120), (84, -200)], 9)
    bloque(c, -90, -125, 180, 125, 0x7A5638, 9, 12)
    elipse(c, -38, -62, 34, 0xD9C79C, 7)
    for y in (-88, -58):
        linea(c, [(22, y), (66, y)], 8)


@objeto("estufa", 160, "icono")
def estufa(c, t, **_):
    linea(c, [(28, -130), (28, -205)], 24)
    bloque(c, -70, -135, 140, 120, 0x3A3D45, 9, 12)
    bloque(c, -42, -95, 84, 56, 0xF08A2C, 7, 6)
    poli(c, [(-22, -42), (0, -88 + 6 * math.sin(t * 9)), (22, -42)], 0xFFD23F, 4)
    linea(c, [(-80, -5), (80, -5)], 11)


@objeto("reloj", 200, "icono")
def reloj(c, t, **_):
    elipse(c, 0, -100, 98, 0xF1ECDF, 13)
    for k in range(12):
        a = k * math.pi / 6
        linea(c, [(78 * math.sin(a), -100 - 78 * math.cos(a)), (88 * math.sin(a), -100 - 88 * math.cos(a))], 6)
    for largo, v, ancho in ((44, .16, 13), (68, 1.9, 8)):
        linea(c, [(0, -100), (largo * math.sin(t * v), -100 - largo * math.cos(t * v))], ancho)


@objeto("gota", 150, "icono")
def gota(c, t, **_):
    poli(c, [(0, -215), (70, -90), (52, -18), (0, 0), (-52, -18), (-70, -90)], 0x4FA3CC, 9, True)
    linea(c, [(-36, -84), (-28, -46)], 10, 0xE4F1F5)


@objeto("pan", 210, "icono")
def pan(c, t, **_):
    poli(c, [(-105, -20), (-100, -90), (-40, -125), (50, -125), (105, -85), (105, -20), (0, 0)], 0xD49A4E, 9, True)
    for x in (-50, 0, 50):
        linea(c, [(x - 14, -98), (x + 10, -58)], 9, 0x9C6B2E)


@objeto("oro", 230, "icono")
def oro(c, t, **_):
    for x, y in ((-75, 0), (0, 0), (75, 0), (-38, -46), (38, -46), (0, -92)):
        elipse(c, x, y - 28, 40, 0xE9B949, 8, 28)
        elipse(c, x, y - 32, 24, 0xF6D97E, 4, 15)


@objeto("municion", 220, "icono")
def municion(c, t, **_):
    for x, y in ((-68, -40), (0, -40), (68, -40), (-34, -98), (34, -98), (0, -156)):
        elipse(c, x, y, 38, 0x3A3D45, 8)
        relleno(c, circulo(x - 12, y - 13, 8), 0x9AA0A8)


@objeto("telegrama", 240, "icono")
def telegrama(c, t, **_):
    bloque(c, -115, -165, 230, 165, 0xE8D9A8, 9, 5)
    texto(c, "TELEGRAMA", 0, -132, 36, 0x4A4036, 0)
    for y in (-96, -66, -36):
        linea(c, [(-86, y), (86 if y != -36 else 20, y)], 7, 0x6B6257)


@objeto("persona", 150, "icono")
def silueta(c, t, **_):
    poli(c, [(-70, 0), (-66, -78), (-30, -108), (30, -108), (66, -78), (70, 0)], 0x5E8C7A, 9, True)
    elipse(c, 0, -150, 44, 0xE2A77C, 9)


@objeto("cuna", 260, "icono")
def cuna(c, t, **_):
    with en(c, 0, 0, 1, 4 * math.sin(t * 2.4)):
        poli(c, [(-125, -120), (-95, -30), (95, -30), (125, -120)], 0xC9A06C, 9)
        poli(c, [(-128, -120), (-120, -205), (-30, -190), (0, -120)], 0xF1ECDF, 8, True)
        linea(c, [(-110, -14), (0, 0), (110, -14)], 15, curvo=True)


@objeto("casa", 250, "icono")
def casa(c, t, **_):
    bloque(c, -95, -120, 190, 120, 0xD9A441, 9)
    poli(c, [(-125, -112), (0, -215), (125, -112)], 0x8C3B2E, 9)
    bloque(c, -24, -78, 48, 78, 0x54391F, 7)


@objeto("sonda", 150, "icono")
def sonda(c, t, **_):
    """Broca de perforación."""
    bloque(c, -20, -230, 40, 110, 0x9AA0A8, 8)
    poli(c, [(-52, -130), (52, -130), (62, -50), (0, 0), (-62, -50)], 0x5E636D, 9)
    for x in (-34, 0, 34):
        elipse(c, x, -62, 13, 0xE9B949, 5)


@objeto("mapa_ruta", 260, "icono")
def mapa_ruta(c, t, **_):
    poli(c, [(-125, -170), (-42, -190), (42, -170), (125, -190), (125, -10), (42, 10), (-42, -10), (-125, 10)], 0xE8D9A8, 9)
    for x in (-42, 42):
        linea(c, [(x, -182), (x, 0)], 4, 0xB9A581)
    for a, b in (((-92, -40), (-62, -74)), ((-40, -88), (-6, -92)), ((18, -98), (50, -120))):
        linea(c, [a, b], 9, 0xC8302B)
    linea(c, [(68, -152), (96, -124)], 11, 0xC8302B)
    linea(c, [(96, -152), (68, -124)], 11, 0xC8302B)


@objeto("gong", 300, "suelo")
def gong(c, t, **_):
    """Gong de emergencia colgado de un marco, vibrando."""
    for x in (-130, 130):
        linea(c, [(x, 0), (x, -470)], 26)
        linea(c, [(x, -4), (x, -466)], 13, 0x8A5A33)
    linea(c, [(-160, -470), (160, -470)], 26)
    linea(c, [(-154, -470), (154, -470)], 13, 0x8A5A33)
    with en(c, 0, -470, 1, 7 * math.sin(t * 8)):
        for x in (-50, 50):
            linea(c, [(x, 0), (x, 120)], 6)
        elipse(c, 0, 200, 105, 0xD9A441, 9)
        elipse(c, 0, 200, 72, 0xE9C45A, 5)
        elipse(c, 0, 200, 26, 0xB9842E, 5)


@objeto("arco", 900, "suelo")
def arco(c, t, **_):
    """Arco de fútbol visto de frente."""
    for i in range(1, 15):
        linea(c, [(-430 + i * 57, -400), (-430 + i * 57, 0)], 3, 0xDCE4E4)
    for i in range(1, 8):
        linea(c, [(-430, -i * 50), (430, -i * 50)], 3, 0xDCE4E4)
    for puntos in ([(-435, 0), (-435, -410)], [(435, 0), (435, -410)], [(-435, -410), (435, -410)]):
        linea(c, puntos, 28)
        linea(c, puntos, 16, 0xF5F5F0)


@objeto("pelota", 130, "suelo")
def pelota(c, t, **_):
    elipse(c, 0, -62, 60, 0xF5F5F0, 8)
    with en(c, 0, -62, 1, 6 * math.sin(t)):
        pts = [(24 * math.sin(k * math.tau / 5), -24 * math.cos(k * math.tau / 5)) for k in range(5)]
        for x, y in pts:
            linea(c, [(x, y), (x * 2.3, y * 2.3)], 5)
        poli(c, pts, 0x23262E, 4)


@objeto("sacos", 380, "suelo")
def sacos(c, t, **_):
    """Sacos de salitre."""
    for x, y in ((-120, 0), (0, 0), (120, 0), (-60, -105), (60, -105), (0, -210)):
        poli(c, [(x - 62, y), (x - 66, y - 60), (x - 44, y - 112), (x + 44, y - 112), (x + 66, y - 60), (x + 62, y)], 0xD8C49A, 8, True)
        linea(c, [(x - 24, y - 92), (x + 24, y - 92)], 7, 0x8A6F48)


@objeto("ficha", 190, "icono")
def ficha(c, t, **_):
    """Ficha con que se pagaba en las salitreras."""
    elipse(c, 0, -95, 92, 0xB98A4A, 10)
    elipse(c, 0, -95, 66, 0xD2A565, 6)
    elipse(c, 0, -95, 20, 0x5A4632, 7)


@objeto("jeringa", 200, "icono")
def jeringa(c, t, **_):
    with en(c, 0, -100, 1, 42):
        linea(c, [(0, 70), (0, 118)], 7)
        bloque(c, -30, -60, 60, 130, 0xEAF4F4, 8, 8)
        relleno(c, caja(-23, -4, 46, 66), 0x4FA3CC)
        linea(c, [(0, -60), (0, -108)], 14)
        linea(c, [(-34, -110), (34, -110)], 14)
        linea(c, [(-46, -60), (46, -60)], 12)


@objeto("corona", 220, "icono")
def corona(c, t, **_):
    poli(c, [(-100, 0), (-112, -140), (-52, -76), (0, -170), (52, -76), (112, -140), (100, 0)], 0xE9B949, 9)
    linea(c, [(-96, -24), (96, -24)], 9, 0xB9842E)
    for x, y in ((-112, -146), (0, -176), (112, -146)):
        elipse(c, x, y, 13, 0xC8302B, 6)


@objeto("volcan", 300, "icono")
def volcan(c, t, **_):
    for x, y, r in ((-20, -215, 40), (34, -240, 46), (0, -285, 52)):
        elipse(c, x, y + 4 * math.sin(t * 2 + x), r, 0x8A8580, 7)
    poli(c, [(-150, 0), (-42, -170), (42, -170), (150, 0)], 0x6B5B52, 9)
    poli(c, [(-42, -170), (42, -170), (24, -110), (4, -138), (-20, -100)], 0xE0632A, 6)


@objeto("lanchas", 860, "agua")
def lanchas(c, t, **_):
    """Dos botes de pesca que chocan entre sí."""
    k = math.sin(t * 3.2)
    for x, lado, color in ((-225, 1, 0xC8432B), (225, -1, 0x2F78A8)):
        with en(c, x + lado * 16 * k, 10 * math.sin(t * 2 + lado), 1, lado * (5 * k - 3)):
            linea(c, [(0, -90), (0, -300)], 10)
            bloque(c, -50, -190, 120, 110, 0xF1ECDF, 8, 6)
            bloque(c, -30, -170, 60, 44, 0x4C6274, 6, 4)
            poli(c, [(-205, -110), (205, -110), (150, 50), (-150, 50)], color, 9, sombra=caja(-210, 5, 420, 60))
            linea(c, [(-190, -82), (190, -82)], 10, 0xF1ECDF)
