"""Muñecos 3D de formas lisas: cuerpo, trajes por época, gestos y caras."""
import math
import random
from dataclasses import dataclass, fields, replace
from functools import lru_cache

from .dibujo import claro, oscuro
from .formas import BARNIZ, HOJA, MATE, METAL, TELA, Malla, curva, escalar, girar, mover
from .motor import Nodo


@dataclass(frozen=True)
class Persona:
    piel: int = 0xE2A77C
    pelo: int = 0x2A1C14
    peinado: str = "corto"      # corto, raya, largo, moño, calvo
    barba: str = ""             # bigote, barba, sombra
    gorro: str = ""
    color_gorro: int = 0x1C2A44
    corte: str = "chaqueta"
    abrigo: int = 0x24344F
    camisa: int = 0xE9E2D0
    detalle: int = 0x6B2A22     # corbata, fajín, franjas o vivos, según el corte
    pantalon: int = 0x1D2433
    calzado: int = 0x1B1715
    bufanda: int | None = None
    arrugas: bool = False
    talla: float = 1.


def _p(**k):
    return Persona(**k)


TRAJES = {
    # Siglo XVI
    "capitan_1520": _p(corte="jubon", abrigo=0x2B2430, detalle=0xB08A3C, pantalon=0x2B2430, gorro="boina", color_gorro=0x4A1F2A, barba="barba"),
    "marinero_1520": _p(corte="tunica", abrigo=0xB9A581, detalle=0x6E4F33, pantalon=0x6A5A48, gorro="lana", color_gorro=0x9A3B2E, barba="sombra", calzado=0x7A5638),
    "conquistador": _p(corte="peto", abrigo=0xA9B0B8, camisa=0x8C2F2B, detalle=0x6E4F33, pantalon=0x5A2A2A, gorro="casco_hierro", color_gorro=0xA9B0B8, barba="barba"),
    "mapuche": _p(corte="manta", abrigo=0x23252E, detalle=0xE9E2D0, pantalon=0x2E2A2A, gorro="cintillo", color_gorro=0xB5352C, peinado="largo", pelo=0x16110E, piel=0xC68A5C, calzado=0xB67C52),
    "guerrero_mapuche": _p(corte="cuero", abrigo=0x7A5638, detalle=0x54391F, pantalon=0x2E2A2A, gorro="cintillo", color_gorro=0xE9E2D0, peinado="largo", pelo=0x16110E, piel=0xC68A5C, calzado=0xB67C52),
    "andino": _p(corte="tunica", abrigo=0xA8452F, detalle=0xE9C45A, pantalon=0xC68A5C, gorro="cintillo", color_gorro=0xE9C45A, peinado="largo", pelo=0x16110E, piel=0xC68A5C, calzado=0x7A5638),
    "gobernador_1641": _p(corte="jubon", abrigo=0x3B2F4A, detalle=0xD9B45A, pantalon=0x3B2F4A, gorro="fedora", color_gorro=0x2A2433, barba="barba", pelo=0x5A4632, calzado=0x3A2A22),
    # Independencia
    "oficial_1814": _p(corte="casaca", abrigo=0x24407A, detalle=0xB5352C, camisa=0xF1ECDF, pantalon=0xE9E2D0, gorro="bicornio", color_gorro=0x17181F, calzado=0x17130F),
    "soldado_1814": _p(corte="casaca", abrigo=0x2F5488, detalle=0xE9E2D0, camisa=0xF1ECDF, pantalon=0xD8D2C2, gorro="morrion", color_gorro=0x17181F, calzado=0x17130F),
    "granadero_andes": _p(corte="casaca", abrigo=0x1F2E52, detalle=0xB5352C, camisa=0x1F2E52, pantalon=0x1F2E52, gorro="morrion", color_gorro=0x17181F, barba="bigote", calzado=0x17130F),
    "realista": _p(corte="casaca", abrigo=0xE4DCC8, detalle=0xB5352C, camisa=0xF1ECDF, pantalon=0xE9E2D0, gorro="morrion", color_gorro=0x17181F, barba="bigote", calzado=0x17130F),
    "arriero": _p(corte="manta", abrigo=0x8C4A32, detalle=0xE0B45A, pantalon=0x4A4036, gorro="sombrero_paja", color_gorro=0xD9BE86, barba="sombra", calzado=0x7A5638),
    # Siglo XIX y comienzos del XX
    "marino_1879": _p(corte="levita", abrigo=0x1B2540, detalle=0xE9B949, camisa=0xF1ECDF, pantalon=0x1B2540, gorro="quepis", color_gorro=0x1B2540, barba="bigote"),
    "marinero_1879": _p(corte="marinera", abrigo=0xE9E5DA, detalle=0x2C4A7C, pantalon=0xE9E5DA, gorro="gorra_marinero", color_gorro=0x1B2540),
    "frances_1861": _p(corte="levita", abrigo=0x4A3558, detalle=0xE9B949, pantalon=0x3A3029, peinado="largo", pelo=0x1E1712, barba="barba"),
    "pampino": _p(corte="camisa", abrigo=0xD8C7A0, detalle=0x8C3B2E, pantalon=0x5A5866, gorro="sombrero_paja", color_gorro=0xE0C88E, barba="bigote", piel=0xCF9468, calzado=0x4F3B2A),
    "pampina": _p(corte="vestido", abrigo=0x4E6A86, camisa=0xE9E2D0, detalle=0x33475C, peinado="moño", pelo=0x2A1C14, piel=0xCF9468, bufanda=0xC9B48A, calzado=0x3A2A22),
    "militar_1907": _p(corte="levita", abrigo=0x3E4E6A, detalle=0xB5352C, pantalon=0x8C2F2B, gorro="quepis", color_gorro=0x3E4E6A, barba="bigote", calzado=0x17130F),
    "marino_1916": _p(corte="levita", abrigo=0x24344F, detalle=0xE9B949, pantalon=0x1D2433, gorro="gorra_marina", color_gorro=0x1C2A44, barba="bigote"),
    "almirante": _p(corte="levita", abrigo=0x1B2334, detalle=0xE9B949, pantalon=0x1B2334, peinado="calvo", pelo=0xB9B4AA, barba="barba", arrugas=True),
    "explorador": _p(corte="chaqueta", abrigo=0x5B4A3A, pantalon=0x3A3029, peinado="raya", arrugas=True),
    "naufrago": _p(corte="sueter", abrigo=0x6E5A46, bufanda=0x7D3B32, gorro="lana", color_gorro=0x7D3B32, barba="barba", pantalon=0x33302C),
    "marinero_1916": _p(corte="sueter", abrigo=0x2E4260, bufanda=0x1E2A40, gorro="lana", color_gorro=0x1E2A40, pantalon=0x22262E),
    "civil_1900": _p(corte="chaqueta", abrigo=0x4A4B52, detalle=0x2C3E5C, pantalon=0x33343A, gorro="bombin", color_gorro=0x26262B, barba="bigote"),
    "presidente_1939": _p(corte="chaqueta", abrigo=0x2A2C35, detalle=0x51231F, pantalon=0x2A2C35, pelo=0x3A322C, peinado="raya", barba="bigote", arrugas=True),
    "poeta_1939": _p(corte="chaqueta", abrigo=0x6B5B47, detalle=0x33475C, pantalon=0x4A4036, gorro="boina", color_gorro=0x33302C),
    "refugiado_1939": _p(corte="chaqueta", abrigo=0x7A6A55, camisa=0xD5CDB8, detalle=0x7A6A55, pantalon=0x4F473C, gorro="boina", color_gorro=0x26262B, barba="sombra", bufanda=0x8A5A3C),
    "refugiada_1939": _p(corte="vestido", abrigo=0x7C3F46, camisa=0xE9E2D0, detalle=0x51272D, peinado="moño", pelo=0x3E2417, bufanda=0xB9A581, calzado=0x3A2A22),
    "obrero_1960": _p(corte="camisa", abrigo=0x9A9478, detalle=0x6E5338, pantalon=0x4B5A6B, gorro="jockey", color_gorro=0x5B4A3A, barba="sombra", calzado=0x4F3B2A),
    "ingeniero_1960": _p(corte="chaqueta", abrigo=0x7E7564, detalle=0x35506A, pantalon=0x4A4438, gorro="fedora", color_gorro=0x5F5446, calzado=0x4F3B2A),
    "vecina_1960": _p(corte="vestido", abrigo=0x5E8C7A, camisa=0xF1ECDF, detalle=0x3F6456, peinado="moño", pelo=0x2A1C14, calzado=0x3A2A22),
    # Actualidad y futuro
    "minero": _p(corte="chaleco", abrigo=0x3D4A5C, detalle=0xF07F2A, pantalon=0x3D4A5C, gorro="casco_lampara", color_gorro=0xF2C53D, barba="sombra", calzado=0x3A2A22),
    "rescatista": _p(corte="chaleco", abrigo=0xC8432B, detalle=0xF2C53D, pantalon=0x2A2F3A, gorro="casco", color_gorro=0xF1ECDF, calzado=0x3A2A22),
    "ingeniero_2010": _p(corte="chaleco", abrigo=0x5B7FA3, detalle=0xD9D24A, pantalon=0x5A5040, gorro="casco", color_gorro=0xF1ECDF, calzado=0x3A2A22),
    "autoridad": _p(corte="chaqueta", abrigo=0x2B3550, detalle=0xA33B32, pantalon=0x2B3550, peinado="raya", pelo=0x4B4640),
    "cientifica": _p(corte="bata", abrigo=0xF1F0EA, camisa=0x5E8C9A, detalle=0x5E8C9A, pantalon=0x33475C, peinado="largo", pelo=0x4A2C1C),
    "vecina": _p(corte="camisa", abrigo=0xC96A4B, detalle=0xA24E34, pantalon=0x33475C, peinado="largo", pelo=0x2A1C14, calzado=0xE9E2D0),
    "joven": _p(corte="camisa", abrigo=0x4F8A78, detalle=0x3A6B5C, pantalon=0x33415C, peinado="corto", calzado=0xE9E2D0),
    "nina": _p(corte="sueter", abrigo=0xD9728A, pantalon=0x3F5C86, peinado="largo", pelo=0x3A2418, calzado=0xE9E2D0, talla=.87),
    "futbolista": _p(corte="camisa", abrigo=0xC8302B, detalle=0x2C4A9C, pantalon=0x2C4A9C, pelo=0x16110E, piel=0xC68A5C, calzado=0xE9B949),
    "arquero": _p(corte="camisa", abrigo=0x4FA36B, detalle=0x2A5C3C, pantalon=0x2A5C3C, pelo=0x16110E, piel=0xD99C70, barba="sombra", calzado=0xE9E2D0),
    "rival": _p(corte="camisa", abrigo=0x9CC9E8, detalle=0x23262E, pantalon=0x23262E, pelo=0x5A3A22, barba="barba", calzado=0xE9E2D0),
    "medico": _p(corte="bata", abrigo=0xF1F0EA, camisa=0x4F8A78, detalle=0x4F8A78, pantalon=0x2B3550, peinado="raya", pelo=0x6B645C, arrugas=True),
    "abuela": _p(corte="vestido", abrigo=0x8A6FA0, camisa=0xF1ECDF, detalle=0x65507A, peinado="moño", pelo=0xD5D1CA, arrugas=True, calzado=0x3A2A22),
    "abuelo": _p(corte="sueter", abrigo=0x7A8B5E, pantalon=0x4F473C, peinado="calvo", pelo=0xD5D1CA, barba="bigote", arrugas=True),
}

_CAMPOS = {f.name for f in fields(Persona)}
_PIELES = (0xE2A77C, 0xD89B72, 0xC68A5C, 0xEDBB95, 0xB97C50, 0xDBA06F)
_PELOS = (0x2A1C14, 0x4A2C1C, 0x16110E, 0x6B4426, 0x8C5A2C, 0x3A322C)


def crear(elenco):
    """Persona a partir de una entrada del elenco de la ficha: traje y, si hace falta, rasgos propios."""
    rasgos = {k: v for k, v in elenco.items() if k not in ("traje", "nombre", "grupo")}
    if elenco.get("traje") not in TRAJES:
        raise ValueError(f"traje desconocido: {elenco.get('traje')}")
    if sobran := set(rasgos) - _CAMPOS:
        raise ValueError(f"rasgos desconocidos: {sorted(sobran)}")
    return replace(TRAJES[elenco["traje"]], **{k: int(v, 16) if isinstance(v, str) and k in ("piel", "pelo", "abrigo", "camisa", "detalle", "pantalon", "color_gorro", "calzado", "bufanda") else v
                                              for k, v in rasgos.items()})


def grupo(elenco):
    """Varias personas con el mismo traje y rasgos distintos, siempre los mismos para la misma ficha."""
    base, azar = crear(elenco), random.Random(elenco["traje"])
    oscura = base.piel == 0xC68A5C
    pieles = _PIELES[1:3] + _PIELES[4:] if oscura else _PIELES
    r = []
    for i in range(elenco["grupo"]):
        tono = azar.uniform(-.22, .22)
        r.append(replace(base, piel=pieles[i % len(pieles)], pelo=base.pelo if oscura or base.arrugas else _PELOS[i % len(_PELOS)],
                         abrigo=claro(base.abrigo, tono) if tono > 0 else oscuro(base.abrigo, -tono),
                         barba=base.barba if not base.barba else azar.choice(("", "sombra", "bigote", base.barba))))
    return r


# ---------- Gestos ----------
# Cada brazo: (separar del cuerpo, levantar al frente, doblar el codo, llevar la mano al centro), en grados.
# Después, la inclinación del cuerpo y la de la cabeza.

_S = math.sin
GESTOS = {
    "quieto": lambda t: ((9, 4, 12, 0), (9, 4, 12, 0), 0, 0),
    "habla": lambda t: ((11, 8, 24, 10), (16, 26 + 7 * _S(t * 3), 72 + 14 * _S(t * 4.3), 12), 1, 2 * _S(t * 3)),
    "señala": lambda t: ((9, 4, 14, 0), (56, 34 + 2 * _S(t * 2), 6, 0), 0, 0),
    "piensa": lambda t: ((13, 18, 88, 62), (10, 38, 122 + 2 * _S(t * 1.6), 26), 2, 7),
    "saluda": lambda t: ((9, 4, 12, 0), (128, 8, 34 + 18 * _S(t * 7), 0), 0, 0),
    "celebra": lambda t: ((150 + 7 * _S(t * 7), 8, 16, 0), (150 + 7 * _S(t * 7 + 1), 8, 16, 0), -2, -8),
    "sostiene": lambda t: ((11, 26, 66, 34), (11, 26, 66 + 2 * _S(t * 2), 34), 2, 9),
    "tiembla": lambda t: ((8, 30 + 1.5 * _S(t * 38), 112, 62), (8, 30 + 1.5 * _S(t * 38 + 1), 112, 62), 6, 8 + _S(t * 34)),
    "trabaja": lambda t: ((10, 42 + 24 * _S(t * 4), 44, 26), (10, 48 + 24 * _S(t * 4), 40, 22), 14 + 7 * _S(t * 4), 6),
    "camina": lambda t: ((8, 26 * _S(t * 6), 24, 0), (8, -26 * _S(t * 6), 24, 0), 4, 0),
    "abatido": lambda t: ((5, 7, 10, 8), (5, 7, 10, 8), 7, 13),
}
CARAS = {  # giro de cejas, altura de cejas, curva de la boca, apertura de ojos
    "serio": (0, 0, 0, 1), "preocupado": (-16, .004, -.4, 1.05), "decidido": (14, -.006, .1, .8), "feliz": (-4, .010, .9, .9),
    "asustado": (-20, .022, -.25, 1.45), "triste": (-22, .0, -.7, .75), "enojado": (24, -.010, -.5, .75),
}

ALTO = 1.76
NEGRO = 0x0B0908


# ---------- Cuerpo ----------

def _torso(p):
    m = Malla()
    largo = {"levita": .52, "casaca": .60, "bata": .40, "tunica": .50, "vestido": .05, "jubon": .74, "cuero": .60, "manta": .74}.get(p.corte, .76)
    vuelo = {"levita": .225, "bata": .23, "tunica": .25, "vestido": .33, "cuero": .23, "casaca": .21}.get(p.corte, .185)
    mat = METAL if p.corte == "peto" else BARNIZ if p.corte == "cuero" else TELA
    cuerpo = p.camisa if p.corte == "bata" else p.detalle if p.corte == "chaleco" else p.abrigo
    if p.corte == "bata":
        cuerpo = p.abrigo
    perfil = [(0, largo), (vuelo, largo), (vuelo * .97, largo + .04), (.176, .92), (.186, 1.10), (.202, 1.25), (.185, 1.345), (.10, 1.41), (.06, 1.44), (0, 1.445)]
    if largo > .7:
        perfil = [(0, .72), (.165, .73), (.183, .80), (.176, .92), (.186, 1.10), (.202, 1.25), (.185, 1.345), (.10, 1.41), (.06, 1.44), (0, 1.445)]
    m.torno(0, 0, 0, curva(perfil[1:-1]), cuerpo, mat, fondo=.70, n=22)
    m.capsula((0, 1.38, 0), (0, 1.48, .005), .062, tinte=p.piel)
    cinto = lambda y, r, c, alto=.022, ma=BARNIZ: m.torno(0, y, 0, [(r - .01, -alto), (r, -alto * .8), (r, alto * .8), (r - .01, alto)], c, ma, fondo=.705, n=22)
    frente = lambda x, y, r=.0125, c=0xE9B949, ma=METAL: m.bola(x, y, _borde(y) * .70 * math.sqrt(max(.05, 1 - (x / _borde(y)) ** 2)), r, tinte=c, mat=ma, n=8)

    def pechera(c, ancho=.066, abajo=1.06):
        m.bola(0, (1.40 + abajo) / 2, .058, ancho, (1.42 - abajo) / 2, .092, c, TELA)
    if p.corte in ("chaqueta", "levita", "bata"):
        pechera(p.camisa, abajo=1.18 if p.corte == "levita" else 1.10)
        for s in (-1, 1):  # solapas
            m.caja(s * .062, 1.17, .128, .038, .21, .02, oscuro(cuerpo, .25) if p.corte != "bata" else 0xDAD8D0, TELA, (-9, s * 16, s * 13))
        if p.corte != "levita":
            m.caja(0, 1.13, .146, .034, .21, .014, p.detalle, TELA, (-8, 0, 0))
            for y in (1.06, .97):
                frente(0, y, .010, NEGRO, MATE)
        else:
            for y in (1.14, 1.05, .96, .87):
                for x in (-.055, .055):
                    frente(x, y, c=p.detalle)
    if p.corte == "casaca":
        pechera(p.camisa, .05, 1.26)
        for s in (-1, 1):
            for y in (1.24, 1.15, 1.06, .97):
                frente(s * .06, y)
            m.torno(s * .205, 1.335, 0, [(0, .035), (.06, .02), (.075, -.01), (.065, -.03)], p.detalle, TELA)
        m.capsula((-.15, 1.33, .10), (.13, .90, .125), .017, tinte=0xE9E2D0, mat=BARNIZ)
        m.capsula((.15, 1.33, .10), (-.13, .90, .125), .017, tinte=0xE9E2D0, mat=BARNIZ)
        cinto(.90, .182, 0xE9E2D0)
    if p.corte in ("camisa", "sueter", "marinera"):
        cinto(.80, .189, p.detalle if p.corte == "camisa" else oscuro(p.abrigo, .3), .026)
        if p.corte == "camisa":
            for s in (-1, 1):
                m.caja(s * .045, 1.36, .085, .07, .05, .03, claro(p.abrigo, .22), TELA, (-28, s * 22, s * 20))
            for y in (1.27, 1.17, 1.07, .97):
                frente(0, y, .008, oscuro(p.abrigo, .4), MATE)
        if p.corte == "marinera":
            m.torno(0, 1.30, 0, [(.205, -.02), (.21, 0), (.15, .075), (.08, .11)], p.detalle, TELA, fondo=.74, n=22)
            m.caja(0, 1.14, .137, .05, .14, .02, NEGRO, TELA, (-8, 0, 0))
    if p.corte == "sueter":
        for y in (.95, 1.08, 1.2):
            cinto(y, _borde(y) + .005, claro(p.abrigo, .08), .012, TELA)
    if p.corte == "chaleco":
        for y in (.88, 1.06):
            cinto(y, _borde(y) + .008, 0xD9DDE0, .020, METAL)
        for s in (-1, 1):
            m.capsula((s * .10, .9, .125), (s * .10, 1.32, .115), .016, tinte=0xD9DDE0, mat=METAL)
        m.caja(0, .78, .124, .012, .56, .02, oscuro(p.detalle, .5), MATE, (-1, 0, 0))
    if p.corte == "jubon":
        m.torno(0, 1.405, 0, [(.06, -.02), (.135, -.018), (.14, 0), (.13, .02), (.06, .03)], 0xF1ECDF, TELA, n=22)
        for s in (-1, 1):
            m.bola(s * .10, .70, 0, .115, .13, .115, claro(p.abrigo, .06), TELA)
        for y in (1.30, 1.21, 1.12, 1.03, .94):
            frente(0, y, c=p.detalle)
        cinto(.84, .184, p.detalle, .014, METAL)
    if p.corte == "tunica":
        cinto(.88, .190, p.detalle, .024)
        cinto(largo + .05, vuelo, p.detalle, .018, TELA)
    if p.corte == "cuero":
        cinto(.88, .190, p.detalle, .03)
        for y in (1.28, 1.19, 1.10, 1.01):
            m.capsula((-.04, y + .02, .128), (.04, y - .02, .13), .006, tinte=p.detalle, n=6)
    if p.corte == "peto":
        cinto(.82, .192, p.detalle, .03)
        m.torno(0, 0, 0, curva([(.18, .80), (.225, .70), (.235, .66)]), p.abrigo, METAL, fondo=.8, n=22)
        m.capsula((0, .84, .128), (0, 1.33, .118), .012, tinte=claro(p.abrigo, .1), mat=METAL)
        m.torno(0, 1.40, 0, [(.06, -.02), (.11, -.015), (.115, .01), (.06, .035)], 0xF1ECDF, TELA)
    if p.corte == "manta":
        m.torno(0, 0, 0, curva([(.385, .70), (.375, .74), (.33, .95), (.275, 1.16), (.225, 1.30), (.12, 1.40), (.065, 1.435)]), p.abrigo, TELA, fondo=.62, n=24)
        for y, r in ((.78, .372), (.84, .358), (1.02, .316), (1.08, .299)):
            m.torno(0, y, 0, [(r - .003, -.014), (r + .004, -.010), (r + .002, .010), (r - .008, .014)], p.detalle, TELA, fondo=.63, n=24)
    if p.corte == "vestido":
        m.torno(0, 1.36, 0, [(.13, -.03), (.14, -.01), (.07, .045)], p.camisa, TELA, fondo=.8)
        cinto(.93, .180, p.detalle, .03, TELA)
        m.placa([(-.09, .92), (.09, .92), (.15, .30), (-.15, .30)], .016, claro(p.camisa, .05), TELA, mover(0, .11, .015) @ girar(x=-7.5))
    if p.bufanda is not None:
        m.torno(0, 1.405, 0, curva([(.07, -.045), (.118, -.03), (.125, .0), (.105, .03), (.07, .04)]), p.bufanda, TELA)
        m.capsula((.05, 1.39, .10), (.07, 1.15, .15), .032, .036, p.bufanda, TELA)
    return m


def _borde(y):
    """Radio del torso a una altura."""
    for (r0, y0), (r1, y1) in zip(_BORDE, _BORDE[1:]):
        if y <= y1:
            return r0 + (r1 - r0) * max(0, (y - y0) / (y1 - y0))
    return .16


_BORDE = ((.183, .80), (.176, .92), (.186, 1.10), (.202, 1.25), (.185, 1.345))


def _pierna(p):
    """Cuelga de la cadera, que está en el origen."""
    m = Malla()
    bota = p.corte in ("casaca", "levita", "peto", "jubon", "chaleco")
    if p.corte != "vestido":
        m.capsula((0, 0, 0), (0, -.66, 0), .088, .066, p.pantalon, TELA)
    m.capsula((0, -.42 if bota else -.66, 0), (0, -.70, 0), .078 if bota else .055, .062, p.calzado, BARNIZ)
    m.bola(0, -.725, .035, .065, .055, .118, p.calzado, BARNIZ)
    return m


def _brazo_alto(p):
    m = Malla()
    piel = p.corte in ("manta", "cuero")
    c = p.piel if piel else p.camisa if p.corte in ("peto",) else p.abrigo
    m.capsula((0, 0, 0), (0, -.27, 0), .066 if p.corte != "peto" else .085, .054, c, MATE if piel else TELA)
    if p.corte == "peto":
        m.bola(0, .01, 0, .09, .075, .09, p.abrigo, METAL)
    return m


def _brazo_bajo(p):
    m = Malla()
    piel = p.corte in ("manta", "cuero")
    c = p.piel if piel else p.camisa if p.corte in ("peto", "vestido") else p.abrigo
    m.capsula((0, 0, 0), (0, -.20, 0), .054, .043, c, MATE if piel else TELA)
    if not piel:
        m.torno(0, -.205, 0, [(.03, -.025), (.05, -.022), (.052, .018), (.03, .022)], p.detalle if p.corte in ("casaca", "levita") else oscuro(c, .2), TELA)
    m.bola(0, -.262, .004, .040, .052, .034, p.piel)
    m.capsula((0, -.245, .025), (0, -.275, .046), .014, tinte=p.piel, n=8)
    return m


# ---------- Cabeza: el origen es la base del cuello, a 1.45 m ----------

RX, RY, RZ, CY = .152, .182, .155, .170


def _cara_z(x, y):
    """Profundidad de la cara en un punto, para pegar los rasgos a la superficie."""
    return RZ * math.sqrt(max(.02, 1 - (x / RX) ** 2 - ((y - CY) / RY) ** 2))


def _gorro(m, p):
    c, y = p.color_gorro, CY + .088
    copa = lambda alto, r=.163, mat=TELA, tinte=c, base=y: m.torno(0, base, -.004, curva([(r, 0), (r * 1.01, alto * .35), (r * .86, alto * .78), (r * .45, alto * .98), (0, alto)]), tinte, mat, n=20)
    cinta = lambda tinte, alto=.018, r=.167, mat=TELA, base=y: m.torno(0, base, -.004, [(r - .01, -alto), (r, -alto), (r, alto), (r - .01, alto)], tinte, mat, n=20)
    ala = lambda r, tinte=c, mat=TELA, base=y, cae=.0: m.torno(0, base, -.004, curva([(.15, .012), (r * .8, .008 - cae * .4), (r, -cae), (r * .98, -.012 - cae), (.15, -.006)]), tinte, mat, n=22)
    visera = lambda tinte, mat=BARNIZ, base=y: m.bola(0, base - .012, .115, .115, .016, .10, tinte, mat, (14, 0, 0))
    g = p.gorro
    if g == "boina":
        m.bola(.02, y + .045, -.01, .195, .062, .185, c, TELA, (0, 0, -9))
        cinta(oscuro(c, .3), .016)
    elif g == "lana":
        copa(.155)
        cinta(claro(c, .1), .032, .172)
        m.bola(0, y + .165, 0, .036, tinte=claro(c, .2), mat=HOJA)
    elif g == "casco_hierro":  # morrión español
        copa(.17, mat=METAL)
        m.torno(0, y, 0, curva([(.15, .02), (.22, -.012), (.262, .035)]), c, METAL, fondo=1.12)
        m.bola(0, y + .13, 0, .016, .10, .155, c, METAL)
    elif g == "cintillo":
        cinta(c, .020, .164, base=y - .008)
    elif g == "fedora":
        copa(.145)
        ala(.235, cae=.004)
        cinta(NEGRO, .02, .168, base=y + .03)
    elif g == "bicornio":
        m.bola(0, y + .075, 0, .285, .135, .075, c, TELA, desde=-40)
        copa(.13)
        m.bola(.07, y + .10, .072, .03, tinte=p.detalle, mat=TELA)
    elif g == "morrion":  # chacó de los soldados de la Independencia
        m.torno(0, y - .01, -.004, [(.158, 0), (.150, .13), (.172, .235), (.165, .245), (0, .245)], c, BARNIZ, n=20)
        cinta(0xE9B949, .012, .160, METAL)
        visera(c)
        m.bola(0, y + .12, .150, .034, .042, .014, 0xE9B949, METAL)
        m.capsula((0, y + .24, .13), (0, y + .33, .12), .022, .028, p.detalle, HOJA)
    elif g == "sombrero_paja":
        copa(.125, mat=HOJA)
        ala(.255, mat=HOJA, cae=-.004)
        cinta(p.detalle, .02, .168, base=y + .025)
    elif g == "quepis":
        m.torno(0, y - .005, -.004, [(.160, 0), (.152, .105), (.145, .118), (0, .112)], c, TELA, n=20)
        cinta(p.detalle, .016, .163)
        visera(NEGRO)
    elif g == "gorra_marinero":
        m.torno(0, y, -.004, curva([(.155, 0), (.158, .04), (.205, .075), (.19, .098), (0, .102)]), 0xE9E5DA, TELA, n=20)
        cinta(c, .024, .162)
    elif g == "gorra_marina":
        m.torno(0, y, -.004, curva([(.155, 0), (.160, .045), (.205, .085), (.185, .11), (0, .112)]), c, TELA, n=20)
        cinta(NEGRO, .022, .164)
        visera(NEGRO)
        m.bola(0, y + .035, .168, .026, .026, .012, 0xE9B949, METAL)
    elif g == "bombin":
        copa(.155)
        ala(.225, cae=-.012)
        cinta(NEGRO, .016, .167, base=y + .022)
    elif g == "jockey":
        copa(.105)
        visera(c, TELA)
    elif g in ("casco", "casco_lampara"):
        copa(.15, .175, BARNIZ)
        ala(.212, mat=BARNIZ, cae=.006)
        m.bola(0, y + .085, 0, .022, .085, .16, claro(c, .15), BARNIZ)
        if g == "casco_lampara":
            m.tubo((0, y + .06, .165), (0, y + .055, .205), .034, tinte=0x22242A, mat=METAL)
            m.bola(0, y + .055, .206, .028, .028, .010, 0xFFF1C8, brillo=5.)


def _cabeza(p, cara):
    m = Malla()
    m.bola(0, CY, 0, RX, RY, RZ, p.piel, n=28)
    m.bola(0, CY - .03, RZ - .004, .020, .026, .022, claro(p.piel, .05), n=12)
    for s in (-1, 1):
        m.bola(s * (RX - .002), CY - .012, -.008, .018, .034, .024, p.piel, n=10)
    if p.peinado != "calvo":
        m.bola(0, CY + .012, -.018, RX + .012, RY + .010, RZ + .010, p.pelo, HOJA, (-26, 0, 0), desde=8, n=34)
        m.bola(0, CY + .01, -.055, RX + .008, RY * .86, RZ * .80, p.pelo, HOJA, n=22)
        if p.peinado == "raya":
            m.bola(-.05, CY + .150, .055, .10, .042, .075, p.pelo, HOJA, (0, 0, 16))
        if p.peinado == "largo":
            m.torno(0, 0, -.050, curva([(.10, -.10), (.150, -.07), (.158, .05), (.158, .17), (.13, .24)]), p.pelo, HOJA, fondo=.62)
        if p.peinado == "moño":
            m.bola(0, CY + .17, -.085, .066, tinte=p.pelo, mat=HOJA)
    else:
        m.bola(0, CY - .02, -.045, RX + .008, .055, RZ * .84, p.pelo, HOJA)
    if p.gorro:  # algo echado hacia atrás, para que se vea la cara
        g = Malla()
        _gorro(g, p)
        m.sumar(g, mover(0, CY, 0) @ girar(x=-7) @ mover(0, -CY, 0))
    pelo = p.pelo if p.pelo != p.piel else oscuro(p.pelo)
    if p.barba == "barba":
        m.bola(0, CY - .118, .040, .112, .088, .118, pelo, HOJA)
        for s in (-1, 1):
            m.capsula((s * .128, CY + .0, .055), (s * .085, CY - .10, .098), .030, .034, pelo, HOJA)
    if p.barba in ("bigote", "barba"):
        for s in (-1, 1):
            m.capsula((s * .006, CY - .064, RZ - .006), (s * .056, CY - .076, RZ - .028), .016, .009, pelo, HOJA)
    if p.barba == "sombra":
        m.bola(0, CY - .083, .012, .125, .088, .134, oscuro(p.piel, .38))
    giro, alto, _, _ = CARAS[cara]
    for s in (-1, 1):
        y = CY + .063 + alto
        d, z = .026 * math.tan(math.radians(giro)), _cara_z(.056, y)
        m.capsula((s * .034, y - d, z + .006), (s * .080, y + d, _cara_z(.080, y) + .004), .0074, .0060, oscuro(pelo, .2), n=10)
        if p.arrugas:
            m.capsula((s * .045, CY + .000, _cara_z(.045, CY)), (s * .078, CY - .006, _cara_z(.078, CY)), .0035, tinte=oscuro(p.piel, .3), n=6)
    return m


def _ojos(cara):
    m = Malla()
    a = CARAS[cara][3]
    for s in (-1, 1):
        z = _cara_z(.053, CY + .022)
        m.bola(s * .053, 0, z + .001, .0125, .0195 * a, .007, NEGRO, BARNIZ, (0, s * 16, 0), n=18)
        m.bola(s * .053 + .004, .007 * a, z + .0068, .0036, tinte=0xFFFFFF, brillo=.35, n=6)
    return m


def _boca(cara):
    """Un trazo que se curva con el ánimo. Al hablar se abre."""
    m, c = Malla(), CARAS[cara][2]
    pts = []
    for i in range(9):
        x = (i / 4 - 1) * .032
        pts.append((x, c * .017 * ((x / .032) ** 2 - .5), _cara_z(x, CY - .096) + .003))
    for a, b in zip(pts, pts[1:]):
        m.capsula(a, b, .0052, tinte=0x3A1512, n=8)
    return m


_BOCA_ABIERTA = Malla().bola(0, 0, RZ * .80 + .006, .021, .020, .012, 0x260B0A, n=12)


@lru_cache(64)
def _partes(p, cara):
    return _torso(p), _pierna(p), _brazo_alto(p), _brazo_bajo(p), _cabeza(p, cara), _ojos(cara), _boca(cara)


def persona(p, sitio, t, gesto="quieto", cara="serio", mira=0., habla=0., fase=0., lleva=None, paso=0.):
    """Piezas para dibujar a alguien de pie en `sitio` (matriz). `mira` gira la cabeza en grados y `lleva` es una malla para la mano."""
    torso, pierna, alto, bajo, cabeza, ojos, boca = _partes(p, cara)
    izq, der, inclina, agacha = GESTOS[gesto](t + fase)
    largo = p.corte in ("levita", "bata", "tunica", "vestido", "casaca")  # con ropa larga, las piernas no pueden atravesarla
    inclina *= .35 if largo else 1
    if lleva is not None and gesto in ("quieto", "camina", "abatido"):
        der = (14, 26, 68, 4)
    aire = _S((t + fase) * 1.7)
    anda = (13 if largo else 26) * _S((t + fase) * 6) if gesto == "camina" else 0
    raiz = sitio @ escalar(p.talla) @ mover(0, .012 * abs(_S((t + fase) * 6)) if anda else 0, 0)
    tronco = raiz @ mover(0, .76, 0) @ girar(x=inclina, y=3 * _S(t * .7 + fase)) @ mover(0, -.76, 0) @ escalar(1, 1 + .004 * aire, 1 + .012 * aire)
    r = [Nodo(torso, tronco, True)]
    for s in (-1, 1):
        r.append(Nodo(pierna, raiz @ mover(s * .092, .78, 0) @ girar(x=s * anda), True))
    ancho = .196
    for s, (sep, frente, codo, centro) in ((-1, izq), (1, der)):
        hombro = tronco @ mover(s * ancho, 1.302, 0) @ girar(z=s * sep) @ girar(x=-frente)
        ante = hombro @ mover(0, -.27, 0) @ girar(y=-s * centro) @ girar(x=-codo)
        r += [Nodo(alto, hombro, True), Nodo(bajo, ante, True)]
        if s == 1 and lleva is not None:
            mano = (ante @ mover(0, -.27, .01))[:3, 3]
            giro = sitio.copy()
            giro[:3, 3] = mano
            r.append(Nodo(lleva, giro))
    c = tronco @ mover(0, 1.45, 0) @ girar(y=mira, x=agacha + 1.2 * aire)
    guiño = .1 if (t + fase * 1.3) % 3.7 < .13 else 1.
    r += [Nodo(cabeza, c, True), Nodo(ojos, c @ mover(0, CY + .022, 0) @ escalar(1, guiño, 1), True)]
    r.append(Nodo(_BOCA_ABIERTA, c @ mover(0, CY - .096, .024) @ escalar(1, .25 + habla, 1)) if habla > .12 else Nodo(boca, c @ mover(0, CY - .096, 0)))
    return r


def altura(p):
    """Hasta dónde llega, con sombrero."""
    return (ALTO + (.30 if p.gorro == "morrion" else .08 if p.gorro and p.gorro != "cintillo" else .02)) * p.talla
