"""Personajes recortables: cuerpo, trajes por época, gestos y caras."""
import math
import random
from dataclasses import dataclass, fields, replace

import skia

from .dibujo import LINEA, camino, caja, circulo, claro, en, forma, linea, oscuro, poli, relleno, trazo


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


# ---------- Gestos: (hombro izq., codo izq., hombro der., codo der.) en grados desde la vertical ----------

GESTOS = {
    "quieto": lambda t: (12, 8, 12, 8),
    "habla": lambda t: (14, 12, 34 + 6 * math.sin(t * 5), 62 + 10 * math.sin(t * 7)),
    "señala": lambda t: (12, 10, 78 + 3 * math.sin(t * 4), 6),
    "piensa": lambda t: (22, -88, 28, 132 + 3 * math.sin(t * 2)),
    "saluda": lambda t: (12, 8, 128, 26 + 16 * math.sin(t * 9)),
    "celebra": lambda t: (158 + 6 * math.sin(t * 8), 8, 158 + 6 * math.sin(t * 8 + 1), 8),
    "sostiene": lambda t: (14, 10, 30, 78 + 3 * math.sin(t * 2.2)),
    "tiembla": lambda t: (24, -76 + 2 * math.sin(t * 40), 24, -76 + 2 * math.sin(t * 40 + 1)),
    "trabaja": lambda t: (30 + 22 * math.sin(t * 5), 40, 38 + 22 * math.sin(t * 5), 46),
    "camina": lambda t: (12 + 20 * math.sin(t * 7), 14, 12 - 20 * math.sin(t * 7), 14),
    "abatido": lambda t: (6, 4, 6, 4),
}
CARAS = {  # giro de cejas, altura de cejas, curva de la boca, apertura de ojos
    "serio": (0, 0, 0, 1), "preocupado": (-12, 0, -8, 1), "decidido": (13, 8, 3, .82), "feliz": (-3, -8, 17, 1),
    "asustado": (-14, -18, -10, 1.22), "triste": (-15, 2, -14, .94), "enojado": (20, 12, -9, .78),
}


def _brazo(c, lado, hombro, codo, p, objeto):
    corta = p.corte == "manta"
    manga = p.piel if corta or p.corte == "cuero" else (p.camisa if p.corte in ("peto", "vestido") else p.abrigo)
    with en(c, lado * 98, -700, 1, -hombro * lado, lado):
        with en(c, 0, 150, 1, -codo):
            if objeto:
                with en(c, 0, 178, 1, 0, lado):
                    objeto(c)
            forma(c, circulo(0, 172, 33, 36), p.piel, 8)
            linea(c, [(-10, 186), (-8, 203)], 4)
            linea(c, [(6, 188), (8, 204)], 4)
            forma(c, caja(-27, -24, 54, 172, 24), manga, 8, caja(-30, -30, 24, 190))
            if not corta and p.corte != "cuero":
                if p.corte in ("casaca", "levita"):
                    forma(c, caja(-29, 104, 58, 40, 8), p.detalle, 6)
                else:
                    linea(c, [(-25, 120), (25, 120)], 5)
        forma(c, caja(-31, -26, 62, 200, 30), manga, 8, caja(-34, -30, 26, 210))
        if p.corte == "peto":
            forma(c, circulo(0, -4, 46, 40), p.abrigo, 8)
        elif p.corte == "casaca":
            forma(c, circulo(0, -20, 44, 20), 0xE9B949, 6)
            for x in (-26, -9, 9, 26):
                linea(c, [(x, -8), (x * 1.1, 14)], 6, 0xE9B949)


def _torso(c, p):
    largo = {"levita": -330, "jubon": -420, "peto": -430, "tunica": -250, "manta": -330, "cuero": -360, "vestido": -120, "bata": -230}.get(p.corte, -405)
    ancho = {"vestido": 175, "tunica": 132, "manta": 178}.get(p.corte, 118)
    sombra = camino([(-190, -760), (-62, -750), (-48, 0), (-190, 0)])
    if p.corte == "casaca":
        for s in (-1, 1):
            poli(c, [(s * 20, -470), (s * 116, -480), (s * 128, -230), (s * 78, -235)], oscuro(p.abrigo, .15), 8)
    if p.corte == "manta":
        poli(c, [(-92, -742), (92, -742), (178, -600), (186, largo + 30), (0, largo + 95), (-186, largo + 30), (-178, -600)], p.abrigo, 9, sombra=sombra)
        for y in (-560, -470):
            n = [(-172 + 43 * i, y + (18 if i % 2 else -10) + 20) for i in range(9)]
            linea(c, n, 11, p.detalle)
        linea(c, [(-46, -745), (0, -705), (46, -745)], 9, oscuro(p.abrigo, .4), True)
        return
    base = p.camisa if p.corte in ("chaleco", "bata") else p.abrigo
    if p.corte == "chaleco":
        base = p.abrigo
    poli(c, [(-112, -718), (-60, -745), (60, -745), (112, -718), (106, -560), (ancho, largo), (-ancho, largo), (-106, -560)], base, 9, sombra=sombra)
    if p.corte in ("chaqueta", "levita", "bata"):
        cuello = p.abrigo
        if p.corte == "bata":
            for s in (-1, 1):
                poli(c, [(s * 60, -745), (s * 112, -718), (s * 106, -560), (s * ancho, largo), (s * 26, largo), (s * 30, -600)], p.abrigo, 7)
        else:
            poli(c, [(-46, -745), (46, -745), (0, -590)], p.camisa, 6)
            poli(c, [(-10, -720), (10, -720), (15, -640), (0, -612), (-15, -640)], 0x1A1D26 if p.corte == "levita" else p.detalle, 5)
        for s in (-1, 1):
            poli(c, [(s * 46, -748), (s * 80, -738), (s * 74, -650), (s * (24 if p.corte == "bata" else 2), -580)], claro(cuello, .1), 6)
        if p.corte == "levita":
            linea(c, [(0, -585), (0, largo + 6)], 6)
            for yb in (-540, -470, -400):
                for s in (-1, 1):
                    forma(c, circulo(s * 38, yb, 10), p.detalle, 4)
        elif p.corte == "chaqueta":
            linea(c, [(0, -585), (0, largo + 6)], 6)
            for yb in (-545, -480):
                forma(c, circulo(18, yb, 8), 0x2B211A, 3)
            linea(c, [(40, -600), (84, -604)], 5)
    elif p.corte == "casaca":
        poli(c, [(-52, -745), (52, -745), (62, -600), (40, largo), (-40, largo), (-62, -600)], p.detalle, 7)
        poli(c, [(-34, -745), (34, -745), (20, -690), (-20, -690)], p.camisa, 5)
        for yb in (-660, -605, -550, -495):
            for s in (-1, 1):
                forma(c, circulo(s * 36, yb, 8), 0xE9B949, 3)
        poli(c, [(-100, -735), (-66, -745), (112, -440), (84, -430)], 0xF1ECDF, 6)
        forma(c, caja(-118, largo - 24, 236, 34, 6), 0xF1ECDF, 6)
    elif p.corte == "peto":
        poli(c, [(-84, -735), (84, -735), (100, -600), (70, -470), (0, -440), (-70, -470), (-100, -600)], claro(p.abrigo, .12), 8)
        linea(c, [(0, -730), (0, -445)], 6)
        linea(c, [(-66, -690), (-78, -600), (-56, -500)], 5, claro(p.abrigo, .6), True)
        forma(c, caja(-116, -446, 232, 32, 6), p.detalle, 6)
    elif p.corte == "jubon":
        for x in (-60, -20, 20, 60):
            linea(c, [(x, -735), (x * 1.1, largo + 12)], 5, p.detalle)
        poli(c, [(-70, -765), (-35, -735), (0, -765), (35, -735), (70, -765), (62, -718), (-62, -718)], 0xF1ECDF, 6)
        forma(c, caja(-116, -452, 232, 28, 6), p.detalle, 6)
        poli(c, [(-122, -424), (122, -424), (140, -330), (-140, -330)], oscuro(p.abrigo, .1), 8)
    elif p.corte in ("tunica", "cuero"):
        poli(c, [(-40, -748), (40, -748), (0, -668)], p.piel, 6)
        forma(c, caja(-118, -470, 236, 30, 6), p.detalle, 6)
        if p.corte == "cuero":
            for y in (-640, -580, -520, -410):
                linea(c, [(-100, y), (0, y + 12), (100, y)], 5, oscuro(p.abrigo, .4), True)
        elif p.piel == 0xC68A5C:
            for i in range(6):
                forma(c, caja(-108 + i * 37, largo - 52, 30, 30), p.detalle if i % 2 else oscuro(p.abrigo, .4), 4)
    elif p.corte == "marinera":
        poli(c, [(-88, -748), (88, -748), (60, -660), (0, -600), (-60, -660)], p.detalle, 7)
        poli(c, [(-34, -748), (34, -748), (0, -668)], p.piel, 5)
        poli(c, [(-14, -618), (14, -618), (26, -520), (0, -500), (-26, -520)], 0x17181F, 5)
    elif p.corte == "vestido":
        poli(c, [(-60, -748), (-20, -748), (0, -700), (20, -748), (60, -748), (34, -676), (0, -664), (-34, -676)], p.camisa, 6)
        forma(c, caja(-112, -520, 224, 30, 6), p.detalle, 6)
        for x in (-80, -30, 30, 80):
            linea(c, [(x, -486), (x * 1.6, largo + 14)], 4, oscuro(p.abrigo, .35))
    elif p.corte == "chaleco":
        for s in (-1, 1):
            poli(c, [(s * 40, -745), (s * 100, -725), (s * 104, -560), (s * 114, largo), (s * 10, largo), (s * 10, -600)], p.detalle, 7)
            linea(c, [(s * 66, -728), (s * 66, largo + 10)], 15, 0xEDEFE6)
        linea(c, [(-108, -505), (108, -505)], 17, 0xEDEFE6)
    elif p.corte == "camisa":
        poli(c, [(-52, -748), (-10, -748), (0, -700), (10, -748), (52, -748), (32, -680), (0, -694), (-32, -680)], claro(p.abrigo, .15), 6)
        linea(c, [(0, -690), (0, largo + 6)], 5, oscuro(p.abrigo, .4))
        forma(c, caja(-118, largo - 20, 236, 26, 4), p.detalle, 6)
    else:  # suéter
        linea(c, [(-40, -745), (0, -724), (40, -745)], 10, oscuro(p.abrigo, .4), True)
        for yb in (-660, -590, -520, -450):
            linea(c, [(-104, yb), (0, yb + 12), (104, yb)], 4, oscuro(p.abrigo, .35), True)


def _gorro(c, p):
    g, k = p.gorro, p.color_gorro
    if g in ("gorra_marina", "quepis"):
        if g == "gorra_marina":
            poli(c, [(-150, -1000), (-110, -1062), (0, -1082), (110, -1062), (150, -1000), (112, -968), (-112, -968)], k, 8, True)
        else:
            poli(c, [(-112, -960), (-96, -1078), (96, -1078), (112, -960)], k, 8)
            forma(c, circulo(0, -1078, 98, 20), claro(k, .12), 7)
        poli(c, [(-117, -985), (117, -985), (120, -935), (-120, -935)], oscuro(k, .4), 7)
        linea(c, [(-112, -944), (112, -944)], 6, 0xE9B949)
        poli(c, [(-112, -937), (112, -937), (84, -906), (0, -896), (-84, -906)], 0x0C0D12, 7)
        forma(c, circulo(0, -985, 24), 0xE9B949, 5)
        linea(c, [(0, -998), (0, -973)], 5)
    elif g == "gorra_marinero":
        forma(c, circulo(0, -1016, 150, 46), 0xF1ECDF, 8)
        poli(c, [(-118, -1000), (118, -1000), (122, -932), (-122, -932)], k, 7)
        poli(c, [(110, -940), (134, -936), (150, -850), (126, -856)], k, 5)
    elif g == "lana":
        poli(c, [(-126, -930), (-118, -1030), (0, -1082), (118, -1030), (126, -930)], k, 8, True)
        forma(c, caja(-128, -962, 256, 48, 20), claro(k, .15), 8)
    elif g == "boina":
        poli(c, [(-122, -940), (-160, -1010), (-60, -1072), (90, -1060), (146, -990), (122, -936)], k, 8, True)
        forma(c, caja(-120, -962, 240, 30, 12), oscuro(k, .3), 7)
    elif g == "casco_hierro":
        poli(c, [(-122, -940), (-112, -1040), (0, -1104), (112, -1040), (122, -940)], k, 8, True)
        linea(c, [(0, -1078), (0, -960)], 8)
        poli(c, [(-168, -930), (-120, -968), (120, -968), (168, -930), (0, -950)], claro(k, .12), 8)
        linea(c, [(-80, -1010), (-60, -1040)], 6, 0xF7FAFC)
    elif g == "cintillo":
        poli(c, [(-122, -972), (0, -958), (122, -972), (124, -934), (0, -920), (-124, -934)], k, 7)
        for x in (-80, -40, 0, 40, 80):
            linea(c, [(x - 9, -944), (x, -956), (x + 9, -944)], 4, claro(k, .7) if k != 0xE9E2D0 else 0xB5352C)
    elif g == "bicornio":
        poli(c, [(-206, -948), (-150, -1030), (0, -1108), (150, -1030), (206, -948), (0, -972)], k, 9, True)
        linea(c, [(-180, -962), (-120, -1022), (0, -1076), (120, -1022), (180, -962)], 7, 0xE9B949, True)
        forma(c, circulo(62, -1010, 20), 0xB5352C, 5)
    elif g == "morrion":
        poli(c, [(-114, -950), (-122, -1120), (122, -1120), (114, -950)], k, 9)
        linea(c, [(-116, -1104), (116, -1104)], 9, 0xE9E2D0)
        forma(c, circulo(0, -1036, 30), 0xE9B949, 6)
        poli(c, [(-10, -1118), (10, -1118), (14, -1176), (-14, -1176)], p.detalle, 6)
        poli(c, [(-114, -950), (114, -950), (86, -912), (0, -902), (-86, -912)], 0x0C0D12, 7)
    elif g in ("sombrero_paja", "fedora"):
        ancho = 218 if g == "sombrero_paja" else 176
        poli(c, [(-108, -960), (-96, -1080), (-30, -1096), (0, -1078), (30, -1096), (96, -1080), (108, -960)], k, 8, True)
        forma(c, caja(-110, -988, 220, 34, 6), oscuro(k, .45), 6)
        poli(c, [(-ancho, -952), (-110, -980), (110, -980), (ancho, -952), (90, -924), (-90, -924)], k, 8, True)
    elif g == "bombin":
        poli(c, [(-112, -950), (-112, -1060), (0, -1116), (112, -1060), (112, -950)], k, 8, True)
        poli(c, [(-158, -962), (0, -978), (158, -962), (120, -926), (-120, -926)], k, 8, True)
    elif g == "jockey":
        poli(c, [(-128, -938), (-138, -1010), (-40, -1066), (90, -1050), (134, -980), (126, -938)], k, 8, True)
        poli(c, [(-70, -950), (124, -950), (150, -912), (-30, -912)], oscuro(k, .25), 7, True)
    elif g in ("casco", "casco_lampara"):
        poli(c, [(-128, -946), (-120, -1050), (0, -1108), (120, -1050), (128, -946)], k, 8, True)
        linea(c, [(-34, -1088), (-40, -966)], 6, oscuro(k, .3))
        linea(c, [(34, -1088), (40, -966)], 6, oscuro(k, .3))
        forma(c, caja(-146, -966, 292, 32, 14), claro(k, .15), 8)
        if g == "casco_lampara":
            forma(c, circulo(0, -1016, 32), 0x3A3D45, 7)
            forma(c, circulo(0, -1016, 19), 0xFFF6C8, 5)


def _cara(c, p, cara, habla, parpadeo, mira):
    giro, sube, boca, abre = CARAS[cara]
    for s in (-1, 1):
        x = s * 42
        if parpadeo:
            linea(c, [(x - 24, -872), (x, -864), (x + 24, -872)], 7, curvo=True)
        else:
            forma(c, circulo(x, -875, 26, 25 * abre), 0xFFFDF6, 6)
            relleno(c, circulo(x + 9 * mira, -874, 11), 0x17130F)
            relleno(c, circulo(x + 9 * mira + 4, -879, 4), 0xFFFFFF)
            if abre < .9:
                linea(c, [(x - s * 27, -890), (x + s * 26, -897)], 7)
        linea(c, [(x - s * 24, -918 + sube + giro), (x + s * 27, -920 + sube - giro * .6)], 12, p.pelo | 0xFF000000)
        linea(c, [(x - 14, -842), (x + 14, -841)], 3, oscuro(p.piel, .45))
    linea(c, [(2, -872), (15, -836), (-4, -830)], 6)
    if p.arrugas:
        linea(c, [(-46, -948), (0, -953), (46, -948)], 4, oscuro(p.piel, .5), True)
        for s in (-1, 1):
            linea(c, [(s * 34, -826), (s * 48, -806)], 4, oscuro(p.piel, .5))
    if p.barba == "sombra":
        relleno(c, circulo(0, -795, 74, 42), p.pelo, 60)
    if habla > .12:
        alto = 6 + 24 * habla
        b = circulo(0, -796, 25 + 5 * habla, alto)
        forma(c, b, 0x5A1D1D, 6)
        c.save()
        c.clipPath(b, skia.ClipOp.kIntersect, True)
        relleno(c, caja(-30, -800 - alto, 60, alto * .75), 0xFFFDF6)
        relleno(c, circulo(0, -796 + alto, 20, alto * .6), 0xC4574F)
        c.restore()
    else:
        linea(c, [(-30, -799 - boca * .5), (0, -799 + boca), (30, -799 - boca * .5)], 7, curvo=True)
    if p.barba == "bigote":
        poli(c, [(0, -824), (26, -826), (52, -806), (30, -806), (0, -812), (-30, -806), (-52, -806), (-26, -826)], p.pelo, 5, True)


def _cabeza(c, p, cara, habla, parpadeo, mira):
    if p.peinado == "largo":
        poli(c, [(-128, -900), (0, -1030), (128, -900), (126, -730), (-126, -730)], p.pelo, 8, True)
    elif p.peinado == "moño" and not p.gorro:
        forma(c, circulo(0, -1062, 52), p.pelo, 8)
    for s in (-1, 1):
        forma(c, circulo(s * 113, -866, 20, 27), p.piel, 7)
    cabeza = camino([(-112, -960), (0, -1024), (112, -960), (126, -860), (78, -752), (0, -730), (-78, -752), (-126, -860)], curvo=True)
    if p.barba == "barba":
        relleno(c, cabeza, p.piel)
        c.save()
        c.clipPath(cabeza, skia.ClipOp.kIntersect, True)
        relleno(c, camino([(-130, -850), (-84, -838), (-52, -822), (0, -830), (52, -822), (84, -838), (130, -850), (130, -700), (-130, -700)]), p.pelo)
        relleno(c, circulo(0, -797, 36, 20), oscuro(p.piel, .15))
        c.restore()
        trazo(c, cabeza, 9)
    else:
        forma(c, cabeza, p.piel, 9, camino([(-140, -1030), (-88, -1030), (-70, -730), (-140, -730)], curvo=True))
    if p.peinado != "calvo" and p.gorro in ("", "cintillo"):
        dx = 34 if p.peinado == "raya" else 0
        poli(c, [(-122, -880), (-126, -985), (-50, -1046), (60, -1040), (126, -980), (120, -880), (98, -925), (30 + dx, -950),
                 (-20 + dx, -968), (-70, -935), (-100, -915)], p.pelo, 8, True)
    else:
        for s in (-1, 1):
            poli(c, [(s * 119, -925), (s * 96, -925), (s * 102, -855), (s * 121, -855)], p.pelo, 6)
    _cara(c, p, cara, habla, parpadeo, mira)
    _gorro(c, p)


def persona(c, p, x, y, escala, t, gesto="quieto", cara="serio", mira=0., habla=0., fase=0., lleva=None):
    """Dibuja a alguien de pie en (x, y). Mide unas 1050 unidades de alto por `escala`. `lleva` es una función que dibuja en la mano."""
    hi, ci, hd, cd = GESTOS[gesto](t + fase)
    if lleva and gesto == "quieto":
        hd, cd = 30, 70
    escala *= p.talla
    resp, anda = math.sin(t * 2.1 + fase), math.sin(t * 7 + fase) if gesto == "camina" else 0
    ladeo = {"trabaja": 5 + 3 * math.sin((t + fase) * 5), "abatido": 1.5}.get(gesto, 0)
    relleno(c, circulo(x, y + 4, 190 * escala, 26 * escala), 0x000000, 70)
    with en(c, x, y, escala, ladeo + .5 * math.sin(t * 1.3 + fase)):
        desnudas = p.corte == "vestido" or p.pantalon == p.piel
        for s in (-1, 1):
            with en(c, 0, -430 - 12 * abs(anda), 1, 13 * anda * s):
                with en(c, 0, 430):
                    if desnudas:
                        poli(c, [(s * 26, -430), (s * 82, -430), (s * 72, -28), (s * 32, -28)], p.piel, 8)
                    else:
                        poli(c, [(s * 12, -430), (s * 92, -430), (s * 80, -28), (s * 22, -28)], p.pantalon, 8,
                             sombra=caja(12 if s > 0 else -92, -440, 24, 430))
                    alto = -150 if p.corte in ("casaca", "peto") else -34
                    poli(c, [(s * 18, alto), (s * 84, alto), (s * 84, -20), (s * 112, 2), (s * 16, 2)], p.calzado, 7)
        with en(c, 0, resp * 4 + (14 if gesto == "abatido" else 0)):
            forma(c, caja(-34, -790, 68, 90), oscuro(p.piel, .12), 8)
            brazos = [(hi, lambda: _brazo(c, -1, hi + 1.5 * resp, ci, p, None)), (hd, lambda: _brazo(c, 1, hd - 1.5 * resp, cd, p, lleva))]
            for a, f in brazos:
                if a > 70:
                    f()
            _torso(c, p)
            if p.bufanda is not None:
                poli(c, [(-72, -770), (72, -770), (80, -712), (-80, -712)], p.bufanda, 7, True)
                poli(c, [(18, -725), (66, -725), (72, -590), (26, -585)], p.bufanda, 7)
            for a, f in brazos:
                if a <= 70:
                    f()
            cabeceo = 1.6 * math.sin(t * 1.7 + fase) + (2.2 * math.sin(t * 9) if habla > .2 else 0) + (7 if gesto == "abatido" else 0)
            with en(c, 0, -780, 1, cabeceo):
                with en(c, 0, 780):
                    _cabeza(c, p, cara, habla, (t + fase) % 3.4 < .13, mira)
