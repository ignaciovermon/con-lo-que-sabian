"""Lugares por época, mapa y clima. Se pintan más grandes que el cuadro para poder mover la cámara."""
import math
import random
from functools import lru_cache
from typing import Callable, NamedTuple

import skia

from . import datos
from .dibujo import AMARILLO, H, W, ancho_texto, bloque, caja, camino, circulo, claro, degradado, elipse, en, forma, linea, oscuro, poli, relleno, resplandor, rgb, salto, suave, texto, trazo
from .objetos import OBJETOS, tempano


class Lugar(NamedTuple):
    dibujar: Callable
    suelo: int | None      # altura donde se apoyan los objetos grandes; None si no se puede estar de pie
    agua: int | None       # línea de flotación de los barcos
    frente: Callable | None = None  # lo que tapa a los barcos: muelle, rocas


LUGARES = {}


def lugar(nombre, suelo=None, agua=None, frente=None):
    def registrar(f):
        LUGARES[nombre] = Lugar(f, suelo, agua, frente)
        return f
    return registrar


# ---------- Terreno ----------

def cielo(c, arriba, abajo, horizonte):
    """El color del horizonte sigue hacia abajo, para que no queden huecos detrás de los cerros."""
    degradado(c, arriba, abajo, -900, horizonte)
    c.drawRect(skia.Rect.MakeLTRB(-900, horizonte - 1, 2000, 2700), skia.Paint(Color=rgb(abajo)))


def olas(c, y, color, t, alto=26, paso=180, vel=60, fondo=H + 700):
    p = skia.Path()
    x = -900 + (t * vel) % paso - paso
    p.moveTo(x, fondo)
    p.lineTo(x, y)
    while x < W + 900:
        p.quadTo(x + paso / 2, y - alto, x + paso, y)
        x += paso
    p.lineTo(x, fondo)
    p.close()
    forma(c, p, color, 6)


@lru_cache(64)
def _cordon(y, semilla, alto, paso):
    r, x, pts, picos = random.Random(semilla), -800, [(-800, y + 900)], []
    while x < W + 900:
        pico = (x + paso / 2 + r.uniform(-30, 30), y - alto * r.uniform(.55, 1))
        pts += [(x, y - alto * .15 * r.random()), pico]
        picos.append(pico)
        x += paso
    return pts + [(x, y + 900)], picos


def montes(c, y, color, semilla, alto, nieve=True, paso=230):
    pts, picos = _cordon(y, semilla, alto, paso)
    poli(c, pts, color, 7)
    for px, py in picos if nieve else ():
        h = (y - py) * .38
        poli(c, [(px, py), (px + h * .62, py + h), (px + h * .2, py + h * .75), (px - h * .1, py + h * 1.1), (px - h * .55, py + h * .85)], 0xEFF5F7, 5)


def suelo(c, y, color, manchas=0, tono=None, semilla=2):
    poli(c, [(-900, y + 14), (0, y - 12), (560, y + 10), (1150, y - 14), (2000, y + 12), (2000, 2700), (-900, 2700)], color, 7, True)
    r = random.Random(semilla)
    for _ in range(manchas):
        x, q = r.uniform(-500, 1600), r.uniform(y + 70, 2100)
        poli(c, [(x - 38, q), (x - 20, q - 22), (x + 16, q - 25), (x + 40, q)], tono or oscuro(color, .2), 5)


def nubes(c, t, y=420, color=0xFFFFFF, a=150, n=5):
    r = random.Random(6)
    for i in range(n):
        x, q, s = (r.uniform(-500, 1700) + t * 14) % 2300 - 600, y + r.uniform(-190, 190), r.uniform(.7, 1.3)
        for dx, dy, rr in ((-80, 0, 60), (0, -30, 82), (85, 0, 64)):
            relleno(c, circulo(x + dx * s, q + dy * s, rr * s, rr * s * .62), color, a)


def arbol(c, x, y, s, semilla=0, color=0x47703F):
    """Pino o araucaria, según la semilla."""
    with en(c, x, y, s):
        if semilla % 3 == 0:
            bloque(c, -14, -430, 28, 430, 0x6E5338, 7)
            for k, (yy, w) in enumerate(((-420, 170), (-460, 140), (-500, 90))):
                poli(c, [(-w, yy + 14), (-w * .5, yy - 26), (0, yy - 40), (w * .5, yy - 26), (w, yy + 14), (0, yy + 28)], oscuro(color, .1 * k), 7, True)
        else:
            bloque(c, -16, -110, 32, 110, 0x5B432D, 7)
            for k in range(3):
                w, yy = 150 - 34 * k, -80 - 115 * k
                poli(c, [(-w, yy), (0, yy - 190), (w, yy)], claro(color, .07 * k), 8, sombra=camino([(20, yy - 200), (w + 20, yy + 10), (w * .35, yy + 10)]))


def rocas(c, puntos, color=0x5C6168):
    for x, y, s in puntos:
        with en(c, x, y, s):
            poli(c, [(-120, 20), (-105, -70), (-30, -125), (50, -105), (118, -40), (130, 20)], color, 9, sombra=camino([(20, -130), (140, -60), (140, 30), (40, 30)]))


# ---------- Mar ----------

@lugar("mar", agua=1290)
def mar(c, t):
    cielo(c, 0x5E9CBF, 0xD9E8E4, 1050)
    nubes(c, t, 520, a=170)
    olas(c, 1010, 0x3F7F9C, t, 14, 150, 18)
    olas(c, 1130, 0x357089, t, 20, 200, -30)


def _olas_frente(c, t):
    olas(c, 1330, 0x2D6079, t, 26, 230, 50)
    olas(c, 1590, 0x245067, t, 30, 260, -60)


@lugar("mar_hielo", agua=1290)
def mar_hielo(c, t):
    cielo(c, 0x5F7D8E, 0xC3D3D6, 1150)
    montes(c, 1010, 0x6F8C9B, 4, 330)
    olas(c, 1010, 0x3F6478, t, 14, 150, 18)
    for x, y, s, k in ((160, 1100, .75, 1), (900, 1090, .95, 5)):
        with en(c, x, y, s):
            tempano(c, t, k)
    olas(c, 1130, 0x34586C, t, 20, 200, -30)


def _hielo_frente(c, t):
    olas(c, 1330, 0x2B4B5F, t, 26, 230, 50)
    for x, y, s, k in ((60, 1530, 1.25, 9), (1030, 1600, 1.35, 13)):
        with en(c, x, y, s):
            tempano(c, t, k)
    olas(c, 1590, 0x223D50, t, 30, 260, -60)


@lugar("estrecho", agua=1300)
def estrecho(c, t):
    cielo(c, 0x6C8496, 0xC9D3CF, 1100)
    nubes(c, t, 480, 0xE9EEF0, 170)
    montes(c, 1080, 0x6B8494, 15, 560, paso=300)
    poli(c, [(-900, 1500), (-900, 560), (-120, 700), (130, 900), (250, 1130), (290, 1500)], 0x47604F, 9, sombra=camino([(-300, 500), (300, 1150), (300, 1500), (60, 1500)]))
    poli(c, [(1900, 1500), (1900, 520), (1260, 640), (980, 860), (850, 1130), (810, 1500)], 0x3B5344, 9)
    for x, y, s in ((-140, 960, .5), (40, 1060, .4), (1160, 960, .5), (990, 1070, .4)):
        arbol(c, x, y, s, 1, 0x35553B)
    olas(c, 1140, 0x3E6A78, t, 16, 190, -30)


@lugar("costa_rocosa", agua=1300)
def costa_rocosa(c, t):
    """Litoral desértico del norte, con rocas a ras de agua."""
    cielo(c, 0x7FB0C4, 0xEADFC2, 1050)
    montes(c, 1050, 0xC29A6B, 31, 420, False, 420)
    montes(c, 1090, 0xA97F52, 12, 190, False, 300)
    olas(c, 1080, 0x3F7F9C, t, 14, 150, 18)
    olas(c, 1160, 0x357089, t, 18, 200, -30)


def _rocas_frente(c, t):
    olas(c, 1340, 0x2D6079, t, 24, 230, 50)
    rocas(c, ((90, 1430, 1.1), (420, 1500, .8), (980, 1450, 1.2)), 0x4C443E)
    for x, y in ((90, 1450), (420, 1512), (980, 1470)):
        linea(c, [(x - 170, y + 4 * math.sin(t * 3)), (x, y + 16), (x + 170, y + 4 * math.sin(t * 3 + 1))], 13, 0xEAF4F4, True)
    olas(c, 1600, 0x245067, t, 30, 260, -60)


@lugar("lago", agua=1290)
def lago(c, t):
    cielo(c, 0x7D97A3, 0xD5DDD3, 1050)
    nubes(c, t, 430, 0xEDF0F0, 190)
    montes(c, 1040, 0x5E7D86, 17, 480, paso=330)
    montes(c, 1080, 0x44664E, 23, 210, False, 260)
    for i in range(12):
        arbol(c, -520 + i * 190, 1110, .42 + .1 * (i % 3), i, 0x3D6340)
    olas(c, 1100, 0x4A7C86, t, 8, 170, 14)
    olas(c, 1240, 0x3F6E79, t, 10, 220, -20)


# ---------- Costa y puertos ----------

def _casas(c, y, colores, semilla, techos=0x6B2F28):
    r, x = random.Random(semilla), -600
    while x < 1700:
        w, h = r.randint(130, 190), r.randint(110, 190)
        bloque(c, x, y - h, w, h + 60, r.choice(colores), 7)
        poli(c, [(x - 14, y + 2 - h), (x + w / 2, y - 60 - h), (x + w + 14, y + 2 - h)], techos, 7)
        for k in range(2):
            bloque(c, x + 24 + k * (w - 84), y + 30 - h, 36, 44, 0xF7E39A, 5)
        x += w + r.randint(4, 26)


@lugar("puerto", suelo=1500, agua=1300)
def puerto(c, t):
    cielo(c, 0x3C5266, 0xC9B79C, 1000)
    montes(c, 930, 0x5C7484, 21, 230)
    _casas(c, 980, (0xB5553C, 0xD9A441, 0x5E8C7A, 0x8C6A4E, 0xC9BFA8), 8)
    olas(c, 1000, 0x3B6174, t, 12, 150, 25)
    olas(c, 1120, 0x31546A, t, 16, 190, -35)


@lugar("puerto_1939", suelo=1500, agua=1300)
def puerto_1939(c, t):
    cielo(c, 0x7FA3B5, 0xE9DCC0, 1000)
    nubes(c, t, 420)
    montes(c, 980, 0x8FA08A, 9, 300, False, 480)
    _casas(c, 985, (0xD9CBB0, 0xC98F6B, 0xB9C4BE, 0xE0C27E), 14, 0x7C4A38)
    for x in (-180, 1010):
        linea(c, [(x, 1010), (x, 560), (x + 230, 640)], 20)
        linea(c, [(x, 1010), (x, 560), (x + 230, 640)], 8, 0x6B6F78)
        linea(c, [(x + 224, 640), (x + 224, 800 + 12 * math.sin(t))], 5)
    olas(c, 1010, 0x4A7F92, t, 12, 150, 25)
    olas(c, 1130, 0x3E6E82, t, 16, 190, -35)


def _muelle(c, t):
    bloque(c, -900, 1420, 2900, 1300, 0x9C7650, 9)
    for k in range(9):
        y = 1420 + 14 * k * k + 40 * k
        linea(c, [(-900, y), (2000, y)], 5, 0x5D422A)
    for x in range(-690, 1900, 360):
        linea(c, [(x, 1420), ((x - 540) * 1.6 + 540, 2300)], 5, 0x5D422A)
    for x in (40, 1040):
        bloque(c, x - 34, 1290, 68, 170, 0x6E4F33, 8, 14)
        linea(c, [(x - 34, 1345), (x + 34, 1345)], 14, 0xD9CBA8)


@lugar("costa", suelo=1440)
def costa(c, t):
    cielo(c, 0x6FA9C4, 0xF0E2C4, 1000)
    nubes(c, t)
    olas(c, 980, 0x3F7F9C, t, 14, 150, 18)
    olas(c, 1080, 0x4C93AE, t, 18, 200, -30)
    linea(c, [(-900, 1190 + 8 * math.sin(t)), (0, 1200), (600, 1185 + 8 * math.sin(t * 1.2)), (2000, 1200)], 30, 0xF4FAFA, True)
    suelo(c, 1210, 0xE0C48E, 14, 0xC4A66E)


@lugar("cubierta", suelo=1440)
def cubierta(c, t):
    """Cubierta de un barco de madera, con el mar detrás."""
    with en(c, 540, 1100, 1, 1.4 * math.sin(t * .9)):
        with en(c, -540, -1100):
            degradado(c, 0x5E8CA8, 0xD9DED2, -500, 1050, -900, 2000)
            nubes(c, t, 420, a=170)
            olas(c, 1030, 0x3F7F9C, t, 22, 190, 40)
    for x in (-420, 210, 1190):
        linea(c, [(x, 1400), (x, -400)], 40)
        linea(c, [(x, 1400), (x, -400)], 24, 0x7A5233)
    for a, b in (((210, 100), (-420, 1300)), ((210, 100), (760, 1300)), ((1190, 100), (620, 1300)), ((1190, 100), (1700, 1300))):
        linea(c, [a, b], 7)
    v = 14 * math.sin(t * 1.4)
    poli(c, [(-60, 120), (480, 120), (520 + v, 400), (470, 640), (-50, 640), (-20 + v, 400)], 0xEFE6CF, 9)
    bloque(c, -900, 1180, 2900, 46, 0x8A5F3B, 9, 6)
    for x in range(-880, 1980, 110):
        bloque(c, x, 1224, 32, 150, 0x7A5233, 7, 6)
    bloque(c, -900, 1370, 2900, 1300, 0xA9825A, 9)
    for k in range(-14, 15):
        linea(c, [(540 + k * 120, 1376), (540 + k * 260, 2600)], 5, 0x6E4F33)


# ---------- Tierra ----------

@lugar("isla_helada", suelo=1330)
def isla_helada(c, t):
    cielo(c, 0x465A6B, 0x9FB2B8, 1100)
    montes(c, 1020, 0x55707F, 11, 620, paso=330)
    montes(c, 1080, 0x3D5563, 3, 300, paso=260)
    olas(c, 1080, 0x365A6C, t, 14, 160, 25)
    suelo(c, 1175, 0xC9D6DA, 26, 0x8397A0)


@lugar("cordillera", suelo=1440)
def cordillera(c, t):
    cielo(c, 0x5B86A8, 0xD5E2E6, 1050)
    nubes(c, t, 380, a=190)
    montes(c, 1020, 0x7E94A3, 27, 760, paso=380)
    montes(c, 1130, 0x5F7484, 5, 430, paso=300)
    suelo(c, 1240, 0xE6EDF0, 20, 0x8B98A0)


@lugar("desierto", suelo=1430)
def desierto(c, t):
    cielo(c, 0x6FB1D0, 0xF6DFB2, 1050)
    resplandor(c, 820, 330, 420, 0xFFF3C4, 230)
    elipse(c, 820, 330, 92, 0xFFE27A, 0)
    montes(c, 1080, 0xC88D63, 41, 360, False, 460)
    montes(c, 1150, 0xDDA873, 18, 170, False, 520)
    suelo(c, 1200, 0xE9C48C, 18, 0xC79A62)
    for y in (1290, 1400, 1560):
        linea(c, [(-600, y), (100, y - 22), (700, y + 6), (1700, y - 20)], 6, 0xCFA468, True)


@lugar("bosque", suelo=1420)
def bosque(c, t):
    cielo(c, 0x6F9AA3, 0xD6E0C3, 1000)
    montes(c, 1030, 0x5F8478, 33, 330, False, 400)
    for i in range(16):
        arbol(c, -640 + i * 155, 1180 + 14 * (i % 2), .85 + .22 * (i * 7 % 3), i, 0x3D6B48)
    for i, x in enumerate((-330, -60, 1090, 1390)):
        arbol(c, x, 1330, 1.55, i + 1, 0x35603F)
    suelo(c, 1230, 0x7FA05C, 22, 0x5E8045)


@lugar("campo", suelo=1430)
def campo(c, t):
    """Valle central, con cerros y álamos."""
    cielo(c, 0x7DB4CE, 0xF0E6C8, 1050)
    nubes(c, t)
    montes(c, 1010, 0x8AA0AC, 45, 470, paso=360)
    montes(c, 1090, 0x9BA96C, 22, 160, False, 420)
    for i in range(9):
        x = -520 + i * 260
        bloque(c, x - 9, 1060, 18, 130, 0x6E5338, 6)
        elipse(c, x, 990, 42, 0x7E9B4B, 7, 130)
    suelo(c, 1180, 0xC4B568, 16, 0x9C8F4B)


@lugar("campamento", suelo=1450)
def campamento(c, t):
    cielo(c, 0x5F7F99, 0xE8D3AC, 1050)
    montes(c, 1040, 0x7E94A3, 27, 560, paso=380)
    suelo(c, 1170, 0xBFA673, 14, 0x957F52)
    for x, y, s in ((-260, 1260, .8), (90, 1230, .62), (420, 1225, .55), (740, 1235, .62), (1120, 1262, .8), (1500, 1260, .85)):
        with en(c, x, y, s):
            poli(c, [(-220, 0), (0, -310), (220, 0)], 0xD8CBA8, 9, sombra=camino([(0, -320), (240, 10), (60, 10)]))
            poli(c, [(-50, 0), (0, -290), (50, 0)], 0x4A4036, 8)


@lugar("plaza_colonial", suelo=1440)
def plaza_colonial(c, t):
    cielo(c, 0x7AA3B8, 0xF0DDB4, 1000)
    nubes(c, t, 360)
    montes(c, 980, 0x8AA0AC, 45, 380, paso=360)
    for x, w in ((-760, 560), (720, 620), (1400, 500)):
        bloque(c, x, 860, w, 380, 0xF1E6CE, 9)
        poli(c, [(x - 34, 868), (x + 40, 760), (x + w - 40, 760), (x + w + 34, 868)], 0xB4593B, 9)
        for k in range(w // 130):
            bloque(c, x + 40 + k * 130, 990, 62, 250, 0x7A5233, 7, 30)
    bloque(c, 60, 700, 420, 540, 0xF6EEDC, 9)
    poli(c, [(30, 706), (270, 560), (510, 706)], 0xB4593B, 9)
    bloque(c, 390, 460, 150, 780, 0xEDE2C8, 9)
    poli(c, [(374, 466), (465, 340), (556, 466)], 0xB4593B, 9)
    linea(c, [(465, 340), (465, 260)], 9)
    linea(c, [(436, 288), (494, 288)], 9)
    bloque(c, 430, 520, 70, 100, 0x4A372A, 7, 34)
    bloque(c, 200, 960, 140, 280, 0x6E4A2C, 8, 70)
    suelo(c, 1230, 0xCDB284, 16, 0xA98F62)


@lugar("barrial", suelo=1440)
def barrial(c, t):
    """Derrumbe que tapa un valle, con barro y troncos."""
    cielo(c, 0x6E8088, 0xC3C8BC, 1000)
    nubes(c, t, 430, 0xD5DADB, 200)
    montes(c, 1010, 0x587270, 17, 470, False, 360)
    poli(c, [(-900, 1500), (-900, 640), (-200, 780), (160, 1010), (520, 1140), (900, 1010), (1260, 800), (2000, 660), (2000, 1500)], 0x8A6A4A, 9, True)
    r = random.Random(12)
    for _ in range(17):
        x, y = r.uniform(-500, 1600), r.uniform(1010, 1200)
        with en(c, x, y, 1, r.uniform(-40, 40)):
            bloque(c, -70, -9, 140, 19, 0x5B432D, 6, 8)
    suelo(c, 1210, 0x7A5B3E, 24, 0x5E452E)
    for x, y in ((180, 1390), (840, 1560), (330, 1720)):
        relleno(c, circulo(x, y, 130, 20), 0x9DB2B5, 170)


@lugar("ribera", suelo=1440)
def ribera(c, t):
    """Pueblo junto a un río ancho."""
    cielo(c, 0x7D97A3, 0xDCE0D2, 1000)
    montes(c, 960, 0x5E7D6A, 19, 260, False, 420)
    _casas(c, 1010, (0xC9BFA8, 0xB98A62, 0x8FA6A0, 0xD0A75E), 25, 0x5C4038)
    olas(c, 1050, 0x4A7C86, t, 9, 170, 40)
    olas(c, 1150, 0x3F6E79, t, 11, 220, 60)
    suelo(c, 1280, 0x8FA264, 16, 0x6B7F47)


# ---------- Interiores ----------

def _pared(c, color, piso):
    bloque(c, -900, -700, 2900, 2000, color, 0)
    for x in range(-820, 2000, 130):
        linea(c, [(x, -700), (x, 1190)], 4, oscuro(color, .15))
    bloque(c, -900, 1150, 2900, 1500, piso, 8)
    bloque(c, -900, 1110, 2900, 50, oscuro(piso, .3), 8)


def _ventana(c, x, y, w, h, arriba=0x3C5266, abajo=0xA9BBC0, marco=0x54391F):
    bloque(c, x, y, w, h, marco, 9)
    degradado(c, arriba, abajo, y + 20, y + h - 20, x + 20, x + w - 20)
    linea(c, [(x + w / 2, y + 20), (x + w / 2, y + h - 20)], 12, marco)
    linea(c, [(x + 20, y + h / 2), (x + w - 20, y + h / 2)], 12, marco)


@lugar("oficina", suelo=1330)
def oficina(c, t):
    """Despacho de comienzos del siglo XX."""
    _pared(c, 0x6E7F6B, 0x7A5638)
    bloque(c, 300, 330, 480, 560, 0x54391F, 9, 6)
    with en(c, 326, 356):
        c.save()
        c.clipPath(caja(0, 0, 428, 508), skia.ClipOp.kIntersect, True)
        relleno(c, caja(0, 0, 428, 508), 0xD9C79C)
        tierra(c, lambda lat, lon: ((lon + 92) * 9.4, (6 - lat) * 8), 0xA9AE78, 5)
        c.restore()
        trazo(c, caja(0, 0, 428, 508), 6)
    for x in (-420, -60, 1210):
        _ventana(c, x, 380, 260, 430)
    bloque(c, 905, 420, 240, 330, 0x54391F, 9, 4)
    bloque(c, 925, 440, 200, 290, 0xE9E2D0, 5)
    linea(c, [(955, 640), (1025, 520), (1095, 640)], 12, 0x4A5B70)


@lugar("tienda", suelo=1430)
def tienda(c, t):
    """Interior de una carpa de campaña, con mesa y mapa."""
    bloque(c, -900, -700, 2900, 3400, 0xB9A47A, 0)
    for k in range(-7, 8):
        poli(c, [(540, -500), (540 + k * 230, 1240), (540 + k * 230 + 115, 1240)], 0xA8926A, 0)
    linea(c, [(540, -700), (540, 1250)], 42)
    linea(c, [(540, -700), (540, 1250)], 26, 0x7A5638)
    poli(c, [(880, 1240), (1010, 520), (1200, 1240)], 0x6F8FA6, 9)
    poli(c, [(900, 1240), (960, 1080), (1060, 1130), (1180, 1240)], 0xDCE5E8, 6)
    suelo(c, 1230, 0x8F7850, 12, 0x6E5B3A)
    resplandor(c, 300, 620, 420, 0xFFD98A, 110)
    elipse(c, 300, 620, 38, 0xFFE9A8, 8)
    linea(c, [(300, 582), (300, 200)], 6)


@lugar("mina", suelo=1430)
def mina(c, t):
    """Refugio a 700 metros bajo tierra."""
    bloque(c, -900, -700, 2900, 3400, 0x2E2A2C, 0)
    r = random.Random(9)
    for _ in range(95):
        x, y, s = r.uniform(-800, 1900), r.uniform(-100, 1180), r.uniform(30, 90)
        poli(c, [(x - s, y + s * .5), (x - s * .7, y - s * .5), (x + s * .3, y - s * .7), (x + s, y), (x + s * .5, y + s * .6)], claro(0x3A3436, r.uniform(0, .13)), 5)
    poli(c, [(-900, -700), (2000, -700), (2000, 480), (1260, 390), (820, 270), (520, 310), (160, 250), (-200, 400), (-900, 470)], 0x1F1C1F, 9, True)
    for x in (-330, 1330):
        bloque(c, x, 330, 58, 920, 0x6E5338, 9)
    bloque(c, -400, 320, 1860, 62, 0x7A5E3F, 9)
    for x in (190, 850):
        linea(c, [(x, 380), (x, 460)], 6)
        resplandor(c, x, 500, 460 + 10 * math.sin(t * 6 + x), 0xFFD98A, 140)
        elipse(c, x, 490, 30, 0xFFF3C4, 7)
    suelo(c, 1230, 0x4C4344, 22, 0x353032)


@lugar("sala_control", suelo=1330)
def sala_control(c, t):
    _pared(c, 0x4C6274, 0x7D8790)
    for k, x in enumerate((-420, 80, 580, 1080)):
        bloque(c, x, 380, 430, 300, 0x23272F, 9, 14)
        relleno(c, caja(x + 20, 400, 390, 260), 0x16323C)
        pts = [(x + 30 + 37 * i, 540 + 60 * math.sin(i * 1.3 + t * 2 + k)) for i in range(11)]
        linea(c, pts, 8, (0x7FE0A8, 0xF2C53D, 0x7EC8D4, 0xF07F2A)[k])
    bloque(c, -900, 960, 2900, 180, 0x8F9AA3, 9, 8)
    for i in range(24):
        elipse(c, -560 + i * 95, 1010, 11, (0xC8302B, 0xF2C53D, 0x7FE0A8)[(i + int(t * 2)) % 3], 5)


@lugar("casa_actual", suelo=1380)
def casa_actual(c, t):
    _pared(c, 0xE3C9A0, 0xA9764A)
    _ventana(c, 60, 360, 400, 440, 0x6FA9C4, 0xF0E2C4, 0xF1ECDF)
    for x in (30, 440):
        poli(c, [(x, 340), (x + 60, 340), (x + 40, 600), (x + 66, 860), (x - 6, 860)], 0xB5553C, 8, True)
    bloque(c, 640, 430, 330, 230, 0x7A5638, 9, 4)
    bloque(c, 662, 452, 286, 186, 0xBFD6D2, 6)
    poli(c, [(664, 636), (750, 520), (820, 590), (880, 540), (946, 636)], 0x6E8F6B, 5)
    for x in (-560, 1160):
        bloque(c, x, 860, 520, 220, 0x5E8C7A, 9, 40)
        bloque(c, x - 30, 990, 580, 160, 0x4F7A69, 9, 40)


@lugar("escuela", suelo=1380)
def escuela(c, t):
    _pared(c, 0xD9D2B4, 0xB08A5A)
    bloque(c, 150, 330, 780, 420, 0x7A5638, 10, 6)
    bloque(c, 180, 360, 720, 360, 0x2F5E4E, 6)
    texto(c, "A  B  C", 540, 480, 120, 0xEDEFE6, 0)
    linea(c, [(260, 620), (820, 620)], 7, 0xBFD0C4)
    for x in (-330, 1150):
        _ventana(c, x, 360, 300, 420, 0x6FA9C4, 0xF0E2C4, 0xF1ECDF)
    for x in (-420, -40, 340, 720, 1100, 1480):
        bloque(c, x, 1120, 250, 34, 0xC9A06C, 8, 6)
        for q in (24, 210):
            linea(c, [(x + q, 1154), (x + q, 1300)], 12)


# ---------- Actualidad y futuro ----------

@lugar("ciudad", suelo=1440)
def ciudad(c, t):
    """Santiago visto desde un parque, con los Andes detrás."""
    cielo(c, 0x6FA9C4, 0xF3E3C6, 1000)
    nubes(c, t, 330)
    montes(c, 960, 0x8E9FB0, 45, 560, paso=380)
    r, x = random.Random(16), -760
    while x < 1850:
        w, h = r.randint(90, 160), r.randint(160, 470)
        k = r.choice((0x9DB0B8, 0xC9BFA8, 0x8297A8, 0xB9A08A))
        bloque(c, x, 1120 - h, w, h + 150, k, 7, sombra=caja(x + w * .7, 1100 - h, w, h + 200))
        for i in range(int(h // 62)):
            for j in range(int(w // 42)):
                relleno(c, caja(x + 14 + j * 40, 1140 - h + i * 60, 20, 30), 0xF7E39A if r.random() < .5 else 0x4C6274)
        x += w + r.randint(0, 22)
    poli(c, [(560, 1130), (580, 330), (610, 250), (640, 330), (690, 1130)], 0x9FC4D2, 9, sombra=camino([(620, 240), (700, 340), (700, 1140), (630, 1140)]))
    for i in range(10):
        elipse(c, -580 + i * 240, 1150, 95, 0x6E9450, 8, 82)
    suelo(c, 1220, 0x9DB565, 14, 0x7A934B)


@lugar("ciudad_seca", suelo=1440)
def ciudad_seca(c, t):
    """La misma ciudad con el parque seco y el aire amarillo."""
    ciudad(c, t)
    c.drawRect(skia.Rect.MakeLTRB(-900, -700, 2000, 1235), skia.Paint(Color=skia.Color(214, 160, 84, 105)))
    suelo(c, 1220, 0xCDA768, 0)
    _grietas(c, 1250)


def _grietas(c, y0):
    r = random.Random(20)
    for _ in range(38):
        x, y = r.uniform(-600, 1700), r.uniform(y0, 2050)
        a = r.uniform(-.5, .5)
        linea(c, [(x, y), (x + 60, y + 34 * a), (x + 105, y + 40 + 20 * a), (x + 175, y + 28)], 7, 0x7D5B34)


@lugar("embalse_seco", suelo=1440)
def embalse_seco(c, t):
    cielo(c, 0x86AFC0, 0xF3DFB4, 1000)
    montes(c, 1000, 0x9C8F80, 45, 520, False, 380)
    poli(c, [(-900, 1240), (-900, 880), (-100, 960), (200, 1090), (900, 1090), (1200, 940), (2000, 860), (2000, 1240)], 0xB08A62, 9)
    for k in range(4):
        linea(c, [(-900, 930 + 60 * k), (-60 + 40 * k, 1000 + 44 * k), (240, 1105 + 22 * k)], 7, 0xE3CFA9, True)
        linea(c, [(2000, 910 + 60 * k), (1180 - 30 * k, 985 + 44 * k), (860, 1105 + 22 * k)], 7, 0xE3CFA9, True)
    suelo(c, 1210, 0xCBA56E, 0)
    relleno(c, circulo(540, 1260, 330, 34), 0x5F9BB0)
    trazo(c, circulo(540, 1260, 330, 34), 7)
    _grietas(c, 1330)


@lugar("faena", suelo=1440)
def faena(c, t):
    """Exterior de una mina en el desierto de Atacama."""
    cielo(c, 0x6FB1D0, 0xF3DDB0, 1050)
    montes(c, 1090, 0xB98A62, 41, 470, False, 400)
    montes(c, 1150, 0xA9764F, 18, 220, False, 330)
    for x, k in ((-420, 0xF1ECDF), (-190, 0x4F8FB5), (1080, 0xF1ECDF), (1330, 0xD9A441)):
        bloque(c, x, 1100, 200, 120, k, 8, 6)
        bloque(c, x + 24, 1126, 44, 40, 0x4C6274, 5)
    suelo(c, 1210, 0xD0A06C, 24, 0xA9784A)


@lugar("estadio", suelo=1440)
def estadio(c, t):
    """Estadio lleno, de noche y con focos."""
    cielo(c, 0x1B2A4A, 0x4A6A94, 1000)
    montes(c, 640, 0x3B4F72, 45, 260, paso=380)
    poli(c, [(-900, 620), (540, 560), (2000, 620), (2000, 1130), (-900, 1130)], 0x55606E, 9)
    r = random.Random(4)
    for fila in range(9):
        for i in range(66):
            x = -880 + i * 44 + 20 * (fila % 2)
            y = 660 + fila * 50 + (5 * math.sin(t * 6 + i) if (i + fila) % 3 == 0 else 0)
            elipse(c, x, y, 15, r.choice((0xC8302B, 0xC8302B, 0xE9E2D0, 0x2C4A9C, 0xE2A77C)), 4)
    for x in (-330, 160, 920, 1410):
        linea(c, [(x, 610), (x, 330)], 16)
        bloque(c, x - 75, 260, 150, 80, 0xE9E5DA, 8, 6)
        resplandor(c, x, 300, 260, 0xFFF3C4, 150)
    bloque(c, -900, 1110, 2900, 80, 0x2C4A9C, 8)
    suelo(c, 1190, 0x5E9C4F, 0)
    for i in range(-3, 8, 2):
        poli(c, [(i * 260, 1194), (i * 260 + 260, 1194), (i * 330 + 240, 2700), (i * 330 - 90, 2700)], 0x6BAB59, 0)
    linea(c, [(-900, 1260), (2000, 1260)], 12, 0xEDEFE6)


@lugar("salitrera", suelo=1440)
def salitrera(c, t):
    """Oficina salitrera en la pampa: chimeneas, casas de calamina y torta de ripio."""
    cielo(c, 0x7FB2C9, 0xF3DDB0, 1050)
    montes(c, 1080, 0xC09468, 41, 260, False, 420)
    poli(c, [(-900, 1190), (-560, 930), (-160, 930), (60, 1190)], 0xB59A7C, 9)
    for x, h in ((300, 560), (460, 640), (620, 520)):
        for i in range(6):
            k = (t * .2 + i / 6 + x) % 1
            relleno(c, circulo(x + 190 * k, 1080 - h - 230 * k, 30 + 70 * k), 0x5A5650, int(130 * (1 - k)))
        poli(c, [(x - 34, 1180), (x - 22, 1080 - h), (x + 22, 1080 - h), (x + 34, 1180)], 0x9C4A36, 9, sombra=caja(x - 40, 400, 28, 900))
    bloque(c, 180, 960, 560, 240, 0x8A7A66, 9)
    poli(c, [(150, 970), (320, 880), (470, 965), (630, 880), (780, 970)], 0x6B5B4C, 9)
    for i in range(5):
        bloque(c, 220 + i * 105, 1030, 54, 70, 0x3A3029, 6)
    for i in range(4):
        x = 850 + i * 230
        bloque(c, x, 1070, 200, 130, (0xD9C79C, 0xC9A98A)[i % 2], 8)
        poli(c, [(x - 14, 1075), (x + 20, 1010), (x + 180, 1010), (x + 214, 1075)], 0x9AA0A0, 8)
        bloque(c, x + 76, 1120, 46, 80, 0x54391F, 6)
    suelo(c, 1195, 0xD9B98A, 24, 0xB48E60)


@lugar("pueblo_ceniza", suelo=1440)
def pueblo_ceniza(c, t):
    """Pueblo del sur bajo la ceniza de un volcán en erupción."""
    cielo(c, 0x6E7580, 0xBDB6AC, 1050)
    montes(c, 1040, 0x66706E, 27, 420, False, 380)
    poli(c, [(150, 1080), (430, 640), (500, 660), (590, 650), (660, 640), (980, 1080)], 0x5B5652, 9)
    r = random.Random(8)
    for i in range(26):
        k = i / 26
        x = 545 + (r.uniform(-1, 1) * (60 + 330 * k)) + 12 * math.sin(t * .9 + i)
        elipse(c, x, 640 - 700 * k, 70 + 120 * k, (0x77726E, 0x8A8580, 0x625E5B)[i % 3], 6)
    _casas(c, 1210, (0xA39A8E, 0x8F9A96, 0xA8938A, 0x9C9C90), 5, 0x6E6660)
    suelo(c, 1200, 0xB4AFA8, 22, 0x948F88)


@lugar("laboratorio", suelo=1330)
def laboratorio(c, t):
    _pared(c, 0xC9DAD8, 0x9FB0B5)
    for x in (-420, 1120):
        _ventana(c, x, 360, 320, 420, 0x6FA9C4, 0xF0E2C4, 0xF1ECDF)
    for y in (420, 620):
        bloque(c, 140, y + 110, 800, 26, 0x7E9196, 8)
        for i in range(7):
            x, k = 190 + i * 112, (0x4FA3CC, 0xE0B84A, 0x7FC08A, 0xC96A4B)[(i + y) % 4]
            bloque(c, x - 24, y + 20, 48, 90, 0xEAF4F4, 7, 8)
            relleno(c, caja(x - 18, y + 62, 36, 42), k)
            bloque(c, x - 14, y, 28, 24, 0x5B6B72, 6, 3)
    bloque(c, -900, 1010, 2900, 140, 0xE9EEEC, 9, 6)


@lugar("mapa")
def _mapa_vacio(c, t):
    mapa(c, t, 1, {"a": [-33, -71]}, [])


# ---------- Mapa ----------

@lru_cache(1)
def _costa():
    return datos.leer("datos/costa.json")


def tierra(c, proy, color, borde=7):
    """Costas reales (Natural Earth, dominio público). Sin fronteras, porque cambian con la época."""
    for anillo in _costa():
        pts = [proy(lat, lon) for lon, lat in anillo]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        if max(xs) > -1200 and min(xs) < 2300 and max(ys) > -900 and min(ys) < 2800:
            hielo = max(lat for _, lat in anillo) < -60
            poli(c, pts, 0xEDF3F5 if hielo else color, borde)


def encuadre(puntos):
    """Proyección que deja todos los puntos (lat, lon) en la mitad superior del cuadro. Devuelve también la escala."""
    lats, lons = [p[0] for p in puntos], [p[1] for p in puntos]
    clat, clon = (min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2
    k = math.cos(math.radians(clat))
    s = min(700 / max(4, (max(lons) - min(lons)) * k), 640 / max(5, max(lats) - min(lats)))
    return (lambda lat, lon: (540 + (lon - clon) * k * s, 800 - (lat - clat) * s)), s


def mapa(c, t, k, puntos, ruta):
    """Mapa con la ruta que avanza según `k`, de 0 a 1. `ruta` son nombres de `puntos` {nombre: [lat, lon]}."""
    proy, _ = encuadre([puntos[r] for r in ruta] or list(puntos.values()))
    cielo(c, 0x4F7387, 0x23404F, 2300)
    for i in range(12):
        linea(c, [(-900, 250 * i - 400), (2000, 250 * i - 560)], 3, 0xFFFFFF, a=26)
    tierra(c, proy, 0x8DA06B)
    sitios = [proy(*puntos[r]) for r in ruta]
    tramos = max(1, len(sitios) - 1)
    for n, (a, b) in enumerate(zip(sitios, sitios[1:])):
        q = suave(k * 1.25 * tramos - n)
        largo = math.hypot(b[0] - a[0], b[1] - a[1])
        total = max(3, int(largo / 42))
        curva = min(90, largo * .16)

        def f(w):
            return a[0] + (b[0] - a[0]) * w + curva * math.sin(w * math.pi) * (b[1] - a[1]) / (largo or 1), \
                a[1] + (b[1] - a[1]) * w - curva * math.sin(w * math.pi) * (b[0] - a[0]) / (largo or 1)
        for i in range(int(total * q)):
            linea(c, [f(i / total), f((i + .55) / total)], 17)
            linea(c, [f(i / total), f((i + .55) / total)], 10, AMARILLO)
    dibujadas = []
    for n, (nombre, (x, y)) in enumerate(zip(ruta, sitios)):
        s = salto((k * 1.25 * tramos - n + .85) * 2.5)
        if s <= 0:
            continue
        elipse(c, x, y, 20 * s, 0xC8302B, 7)
        arriba = y - 62 if n % 2 == 0 else y + 68
        while any(abs(arriba - q) < 58 and abs(x - p) < 420 for p, q in dibujadas):
            arriba += 62 if n % 2 else -62
        dibujadas.append((x, arriba))
        ancho = ancho_texto(nombre.upper(), 50)
        texto(c, nombre.upper(), max(80 + ancho / 2, min(1000 - ancho / 2, x)), arriba, 50, 0xFFFFFF, 13, escala=s)


# ---------- Clima ----------

def _copos(c, t, n, viento, semilla=1, a=210):
    r = random.Random(semilla)
    for _ in range(n):
        x, y, v, q = r.random(), r.random(), r.uniform(.6, 1.4), r.uniform(3, 9)
        relleno(c, circulo((x * 2300 - viento * v * t) % 2300 - 150, (y * 2100 + 420 * v * t) % 2100 - 90, q), 0xFFFFFF, a)


def _lluvia(c, t):
    r = random.Random(3)
    for _ in range(110):
        x, y, v = r.random(), r.random(), r.uniform(.8, 1.3)
        px, py = (x * 2300 - 300 * v * t) % 2300 - 150, (y * 2200 + 1900 * v * t) % 2200 - 150
        linea(c, [(px, py), (px - 12, py + 70)], 5, 0xCFE2EA, a=150)


def _humo_bajo(c, t, color=0x55565C, a=95):
    r = random.Random(5)
    for _ in range(26):
        x, y, q = r.uniform(0, 2300), r.uniform(300, 1750), r.uniform(110, 230)
        relleno(c, circulo((x + 70 * t) % 2500 - 250, y + 26 * math.sin(t + x), q, q * .6), color, a)


CLIMAS = {
    "despejado": lambda c, t: None,
    "nieve": lambda c, t: _copos(c, t, 90, 240),
    "ventisca": lambda c, t: _copos(c, t, 190, 640),
    "lluvia": _lluvia,
    "humo": _humo_bajo,
    "polvo": lambda c, t: _humo_bajo(c, t, 0xD9B47C, 80),
}
TONOS = {"neutro": None, "calido": (0xFFDDA8, .8), "tension": (0xE8705A, .75), "noche": (0x6E86C8, .9), "frio": (0x9CBBE8, .8), "gris": (0xB4B6BE, .85)}

LUGARES["mar"] = LUGARES["mar"]._replace(frente=_olas_frente)
LUGARES["mar_hielo"] = LUGARES["mar_hielo"]._replace(frente=_hielo_frente)
LUGARES["estrecho"] = LUGARES["estrecho"]._replace(frente=_olas_frente)
LUGARES["lago"] = LUGARES["lago"]._replace(frente=lambda c, t: olas(c, 1340, 0x376370, t, 14, 240, 26))
LUGARES["costa_rocosa"] = LUGARES["costa_rocosa"]._replace(frente=_rocas_frente)
LUGARES["puerto"] = LUGARES["puerto"]._replace(frente=_muelle)
LUGARES["puerto_1939"] = LUGARES["puerto_1939"]._replace(frente=_muelle)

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
