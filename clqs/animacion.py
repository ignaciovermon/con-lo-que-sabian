"""Pone en escena el guion: ubica muñecos y objetos, elige el plano, mueve la cámara y agrega los rótulos."""
import json
import math
import os
import subprocess
import zlib
from functools import lru_cache, partial
from multiprocessing import get_context
from pathlib import Path
from typing import NamedTuple

import numpy as np
import skia

from . import personajes
from .dibujo import AZUL, BLANCO, H, NARANJO, NOCHE, ROJO, W, ancho_texto, caja, en, fuente, lienzo, pixeles, rgb, suave, texto
from .escenarios import CLIMAS, LUGARES, ambiente, humareda, llamas, mapa, polvo_en_la_luz
from .formas import BARNIZ, Malla, girar, mover
from .motor import Camara, Motor, Nodo, proyectar
from .objetos import OBJETOS

FPS = 24  # el ritmo del cine


class Formato(NamedTuple):
    """Tamaño del video y lugar de cada rótulo."""
    w: int
    h: int
    subtitulo: int   # centro del subtítulo
    sello: int       # altura del rótulo superior
    cartel: int      # altura del dato grande
    titulo: int      # altura del título de la historia


VERTICAL = Formato(W, H, 400, 235, 1270, 1370)
HORIZONTAL = Formato(1920, 1080, 190, 70, 800, 860)


class Video(NamedTuple):
    """Todo lo que hace falta para pintar cualquier instante. Son datos simples: viajan a los procesos que dibujan."""
    w: int
    h: int
    ficha: dict        # el campo `dibujo` de la ficha
    opciones: tuple
    planos: list       # [{tipo, ini, fin, ...}] en orden y sin huecos
    grupos: list       # [[(palabra, ini, fin)]], lo que se lee a la vez
    nombres: frozenset

    @property
    def fmt(self):
        return VERTICAL if self.h > self.w else HORIZONTAL


# ---------- Puesta en escena ----------

class Figura(NamedTuple):
    persona: personajes.Persona
    x: float
    z: float
    giro: float      # hacia dónde mira el cuerpo, en grados; 0 es hacia la cámara
    fase: float
    datos: dict


class Cosa(NamedTuple):
    nombre: str
    x: float
    z: float


_SOLOS = {1: ((0., 0., 0.),), 2: ((-.46, 0., 24.), (.46, 0., -24.)), 3: ((-.80, -.05, 20.), (.80, -.05, -20.), (0., .30, 0.))}
_FILAS = {2: ((-.38, 0.), (.38, -.15)), 3: ((-.56, -.30), (.56, -.42), (0., .15)), 4: ((-.62, -.55), (.66, -.70), (-.30, .10), (.34, .0)),
          5: ((-.72, -.75), (.74, -.95), (-.46, -.10), (.50, -.22), (.02, .42))}


def colocar(d, ficha):
    """Sitio de cada personaje y objeto, en metros. Devuelve ([Figura], [Cosa])."""
    grupos = [p for p in d["personajes"] if "grupo" in ficha["elenco"][p["quien"]]]
    solos = [p for p in d["personajes"] if p not in grupos]
    figuras, cosas, l = [], [], LUGARES[d["lugar"]]
    en_tierra = [n for n in d["objetos"] if OBJETOS[n].capa == "suelo"]
    corre = 0.
    if d["objetos"] and len(solos) == 1 and not grupos:
        corre = -.55 if en_tierra else -.30
    for p in grupos:
        gente = personajes.grupo(ficha["elenco"][p["quien"]])
        for i, (q, (x, z)) in enumerate(zip(gente, _FILAS[len(gente)])):
            if solos:
                x, z = x * 1.05 - (.25 if len(solos) == 1 else 0), z - 1.15
            figuras.append(Figura(q, x, z, -12 * x, i * 1.7, p))
    for i, (p, (x, z, g)) in enumerate(zip(solos, _SOLOS.get(len(solos), ()))):
        if len(solos) == 1 and grupos:
            x, z, g = .62, .35, -14.
        figuras.append(Figura(personajes.crear(ficha["elenco"][p["quien"]]), x + corre, z, g + (16 if corre else 0), 2.3 * i, p))
    solo_objetos = not figuras
    anchos = [_ancho(n) for n in d["objetos"]]
    for i, n in enumerate(d["objetos"]):
        o = OBJETOS[n]
        if o.capa == "agua":
            lado = (-1, 1)[i] * (anchos[i] * .3 + .4) if len(d["objetos"]) == 2 and all(OBJETOS[k].capa == "agua" for k in d["objetos"]) else 0. if solo_objetos else 1.
            cosas.append(Cosa(n, lado, l.agua + 3.5 * i if solo_objetos else -1.8 * anchos[i] - 2))
        elif len(en_tierra) == 2:
            borde = max(.3, .75 if figuras else .2)
            fondo = -1.3 - anchos[i] * .30 if figuras else -.8
            cosas.append(Cosa(n, (-1, 1)[en_tierra.index(n)] * (anchos[i] / 2 + borde * .5), max(fondo, -2.6) if l.interior else fondo))
        else:
            fondo = -.9 - anchos[i] * .38
            cosas.append(Cosa(n, 0. if solo_objetos else (.35 if len(figuras) > 1 else .25) + anchos[i] * .30, 0. if solo_objetos else max(fondo - (.8 if len(figuras) > 2 else 0), -2.4) if l.interior else fondo - (.9 if len(figuras) > 2 else 0)))
    return figuras, cosas


@lru_cache(None)
def _ancho(nombre):
    """Lo que ocupa un objeto de lado a lado, ya girado hacia su mejor ángulo."""
    p = OBJETOS[nombre].malla().datos[:, :3].astype(float) @ girar(y=OBJETOS[nombre].giro)[:3, :3].T
    return float(np.ptp(p[:, 0]))


@lru_cache(None)
def _esquinas(nombre):
    a, b = OBJETOS[nombre].malla().limites()
    a[1] = max(a[1], 0) if OBJETOS[nombre].capa != "mano" else a[1]
    e = np.array([(x, y, z) for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])], float)
    return e @ girar(y=OBJETOS[nombre].giro)[:3, :3].T


# ---------- Cámara ----------

def _suerte(d):
    """Número fijo para cada escena: la misma escena siempre se filma igual."""
    return zlib.crc32(json.dumps(d, sort_keys=True, ensure_ascii=False).encode())


def elegir_plano(d, figuras):
    """general, medio, primer o espalda, según lo que tiene que verse."""
    n = _suerte(d)
    if d.get("a_un_lado") or not figuras:
        return "general"
    solo = len(figuras) == 1
    gesto = figuras[0].datos["gesto"]
    if solo and d["objetos"]:
        return "espalda" if n % 5 < 2 and gesto in ("quieto", "abatido", "camina", "señala") and not d.get("iconos") else "general"
    if solo and gesto not in ("celebra", "trabaja", "camina"):
        return "primer" if n % 7 < (4 if figuras[0].datos["cara"] in ("asustado", "triste", "preocupado", "enojado") else 1) else "medio"
    if len(figuras) <= 3 and not d["objetos"]:
        return "medio"
    return "general"


def encuadrar(puntos, *a, **k):
    """Igual que `_encuadrar`, pero recuerda lo ya resuelto."""
    return _encuadrar(tuple(tuple(map(float, p)) for p in puntos), *a, **k)


@lru_cache(64)
def _encuadrar(puntos, aspecto, yaw=0., pitch=4., campo=38., arriba=.36, lado=.86, abajo=-.98, techo=None):
    """La cámara más cercana que deja todos los puntos dentro del cuadro, con lo más alto debajo del subtítulo."""
    p = np.asarray(puntos, float)
    centro = (p.min(0) + p.max(0)) / 2
    a, b = math.radians(yaw), math.radians(pitch)
    hacia = np.array([math.sin(a) * math.cos(b), math.sin(b), math.cos(a) * math.cos(b)])
    for dist in np.geomspace(.7, 90, 110):
        mira = centro.copy()
        for _ in range(7):
            cam = Camara(tuple(mira + hacia * dist), tuple(mira), campo, dist)
            q = proyectar(cam, aspecto, p)
            if q[:, 2].min() < .25:
                break
            mira[1] += (q[:, 1].max() - arriba) * dist * math.tan(math.radians(campo / 2))
        if q[:, 2].min() >= .25 and np.abs(q[:, 0]).max() <= lado and q[:, 1].min() >= abajo:
            break
    ojo = np.array(cam.ojo)
    ojo[1] = max(ojo[1], .30)
    if techo:
        ojo[1] = min(ojo[1], techo)
    return cam._replace(ojo=tuple(ojo))


_reposo = {}


def _filmar(d, figuras, cosas, plano, aspecto):
    """Cámara en reposo de una escena. Se calcula una sola vez por plano."""
    clave = _suerte(d), len(figuras), len(cosas), aspecto
    if clave not in _reposo:
        _reposo[clave] = _buscar_camara(d, figuras, cosas, plano, aspecto)
    return _reposo[clave]


def _buscar_camara(d, figuras, cosas, plano, aspecto):
    n, l, pts = _suerte(d), LUGARES[d["lugar"]], []
    piso = {"general": .35 if len(figuras) < 4 else .8, "medio": .92, "primer": 1.22, "espalda": .75}[plano]
    if len(figuras) == 1 and figuras[0].datos["gesto"] in ("camina", "trabaja", "celebra"):
        piso = .05
    for f in figuras:
        alto, medio = personajes.altura(f.persona) + (.28 if f.datos["gesto"] == "celebra" else 0), .22 if plano == "primer" else .34
        pts += [(f.x + s * medio, y, f.z) for s in (-1, 1) for y in (piso, alto)]
    for c in cosas:
        if figuras and OBJETOS[c.nombre].capa == "agua":
            continue  # queda al fondo, sin alejar la cámara de la gente
        e = _esquinas(c.nombre) * (.74, 1, .74) + (c.x, 0, c.z)
        pts += [tuple(x) for x in e]
    lejos = any(OBJETOS[c.nombre].capa == "agua" for c in cosas)
    signo = 1 if n >> 4 & 1 else -1
    yaw = signo * (7 + n % 13)
    pitch = {"tension": -5., "noche": 0.}.get(d["tono"], 3.) + (n >> 8) % 5 - (3 if plano == "primer" else 0)
    if d.get("a_un_lado"):
        yaw, pitch = 0., 3.
    if lejos:
        yaw, pitch = yaw * .4, 2.5
    if len(figuras) > 3:
        pitch += 4
    if plano == "espalda" and cosas:
        yaw = (-1 if cosas[0].x > figuras[0].x else 1) * (12 if not lejos else 5)
    if l.interior:
        yaw *= .7
    return encuadrar(pts or [(-1.5, 0, -1), (1.5, 1.7, -1)], aspecto, yaw, pitch, techo=2.6 if l.interior else None,
                     arriba=.36 if aspecto < 1 else .42, abajo=-1.02, lado=.90 if len(figuras) > 3 else .88)


def _mover(cam, d, k, t, plano):
    """Movimiento lento más un temblor de cámara en mano."""
    ojo, mira = np.array(cam.ojo, float), np.array(cam.mira, float)
    v = ojo - mira
    dist = np.linalg.norm(v)
    lado = np.array([v[2], 0, -v[0]]) / (dist or 1)
    k = .7 * k + .3 * suave(k)
    zoom = {"acercar": 1.10 - .22 * k, "alejar": .92 + .22 * k}.get(d["camara"], 1.03 - .06 * k)
    ojo = mira + v * zoom
    if d["camara"] in ("izquierda", "derecha"):
        paso = (1 if d["camara"] == "derecha" else -1) * (k - .5) * dist
        ojo += lado * paso * .18
        mira += lado * paso * .06
    m = dist * .0035
    ojo += (m * math.sin(t * 1.3), m * math.sin(t * 1.7 + 2), 0)
    mira += (m * .7 * math.sin(t * .9 + 1), m * .7 * math.sin(t * 1.1), 0)
    ojo[1] = max(ojo[1], .25)
    return cam._replace(ojo=tuple(ojo), mira=tuple(mira), foco=float(np.linalg.norm(ojo - mira)), apertura={"primer": .75, "medio": .6, "espalda": .4}.get(plano, .30))


# ---------- Escena ----------

@lru_cache(1)
def _mesa():
    return Malla().caja(0, .86, 0, 3.2, .07, .95, 0x6A3E20, BARNIZ).caja(0, .70, .0, 3.0, .16, .85, 0x4A2A16, BARNIZ)


def _iconos(d, seg):
    """Objetos en primer plano sobre una mesa: (nombre, matriz, tachado, tiempo desde que apareció)."""
    r, iconos = [], d["iconos"]
    for i, x in enumerate(iconos):
        s = seg - .15 - .45 * i
        a, b = OBJETOS[x["objeto"]].malla().limites()
        e = min(.36 / max(b[0] - a[0], .1), .40 / max(b[1] - a[1], .1), 1.6)
        cae = max(0., 1 - max(0., s) * 4) ** 2 * .5
        r.append((x["objeto"], mover((i - (len(iconos) - 1) / 2) * .42, .932 + cae - a[1] * e, 1.35) @ girar(y=OBJETOS[x["objeto"]].giro * .5 + 6 * math.sin(seg * .8 + i)) @ np.diag([e, e, e, 1.]), x["tachado"], s))
    return r


class Escena(NamedTuple):
    nodos: list
    ambiente: object
    camara: Camara
    aire: np.ndarray
    rotulos: list = []   # nombres del mapa: (texto, punto, aparición)
    tachados: list = []  # (esquinas 3D, avance del trazo)


def montar(d, ficha, t, k, seg, aspecto):
    """Escena 3D de un instante. `t` es el tiempo del video, `k` el avance del plano (0 a 1) y `seg` los segundos desde que empezó."""
    if d["lugar"] == "mapa":
        piezas, rotulos = mapa(k, ficha["puntos"], d["ruta"])
        amb = ambiente("mapa", d["tono"], t)
        base = encuadrar([(-.72, .1, -.72), (.72, .1, -.72), (-.72, .1, .72), (.72, .1, .72)], aspecto, (-9, 9)[_suerte(d) % 2], 56, 34, arriba=.34, lado=.80, abajo=-.62 if aspecto < 1 else -.9)
        return Escena([Nodo(*p) for p in piezas], amb, _mover(base, {"camara": d["camara"]}, k, t, "mapa")._replace(apertura=.22), np.zeros((0, 8), "f4"), rotulos)
    l, amb = LUGARES[d["lugar"]], ambiente(d["lugar"], d["tono"], t)
    figuras, cosas = colocar(d, ficha)
    plano = elegir_plano(d, figuras)
    nodos, luces, fuegos, humos, tachados = [Nodo(l.malla(), np.eye(4))], [], list(l.fuego), list(l.humo), []
    iconos = _iconos(d, seg) if d.get("iconos") else []
    if iconos:
        figuras = [f._replace(x=f.x * .8, z=f.z - .55) for f in figuras]
        cosas = [c._replace(z=c.z - 1.2) if OBJETOS[c.nombre].capa == "suelo" else c for c in cosas]
        nodos.append(Nodo(_mesa(), mover(0, 0, 1.30)))
        n = len(iconos)
        pts = [(s * (.21 * n + .02), y, 1.35) for s in (-1, 1) for y in (.80, 1.36)] + ([(0, 1.62, -.5)] if figuras else [])
        cam = _mover(encuadrar(pts, aspecto, (-8, 8)[_suerte(d) % 2], 9, arriba=.30, lado=.94), d, k, t, "general")
        cam = cam._replace(foco=float(np.linalg.norm(np.array(cam.ojo) - (0, 1.1, 1.35))), apertura=.55)
        for nombre, m, tachado, s in iconos:
            if s > 0:
                nodos.append(Nodo(OBJETOS[nombre].malla(), m))
                luces += [((m @ (*p, 1))[:3], c, a) for p, c, a in OBJETOS[nombre].luces]
                if tachado and s > .35:
                    a, b = OBJETOS[nombre].malla().limites()
                    tachados.append(((m @ [*a, 1])[:3], (m @ [*b, 1])[:3], min(1., (s - .35) * 4)))
    else:
        cam = _mover(_filmar(d, figuras, cosas, plano, aspecto), d, k, t, plano)
    for i, c in enumerate(cosas):
        o = OBJETOS[c.nombre]
        m = mover(c.x, 0 if o.capa == "suelo" or l.suelo is None else -.8, c.z) @ girar(y=o.giro) @ (o.mueve(t + i) if o.mueve else np.eye(4))
        nodos.append(Nodo(o.malla(), m))
        luces += [((m @ (*p, 1))[:3], q, a) for p, q, a in o.luces]
        fuegos += [((m @ (*p, 1))[:3], a) for p, a in o.fuego]
        humos += [((m @ (*p, 1))[:3], a) for p, a in o.humo]
    rumbo = math.degrees(math.atan2(cam.ojo[0] - cam.mira[0], cam.ojo[2] - cam.mira[2]))
    for f in figuras:
        x, z, giro, gesto = f.x, f.z, f.giro + rumbo * .6, f.datos["gesto"]
        mira = -f.giro * .35 + rumbo * .3 + 7 * math.sin(t * .6 + f.fase)
        if plano == "espalda" and not iconos:
            giro, mira = 180 + (rumbo - 10 if cosas and cosas[0].x > x else rumbo + 10), 10 * math.sin(t * .5)
        if gesto == "camina":
            g = giro if plano == "espalda" and not iconos else giro + (34 if f.x <= 0 else -34)
            giro, mira = g, mira * .4 - (g - giro) * .5
            avance = (k - .55) * .75
            x, z = x + math.sin(math.radians(g)) * avance, z + math.cos(math.radians(g)) * avance
        habla = max(0., math.sin(t * 15 + f.fase)) if gesto == "habla" and (t * 1.2 + f.fase) % 1 < .8 else 0.
        lleva = f.datos.get("lleva")
        piezas = personajes.persona(f.persona, mover(x, 0, z) @ girar(y=giro), t, gesto, f.datos["cara"], mira, habla, f.fase, OBJETOS[lleva].malla() if lleva else None)
        nodos += piezas
        if lleva and OBJETOS[lleva].luces:
            m = next(q.matriz for q in piezas if q.malla is OBJETOS[lleva].malla())
            luces += [((m @ (*p, 1))[:3], c, a) for p, c, a in OBJETOS[lleva].luces]
    aire = [CLIMAS[d["clima"]](t, amb, cam.ojo)] + [llamas(t, p, a, i) for i, (p, a) in enumerate(fuegos)] + [humareda(t, p, a, amb, i) for i, (p, a) in enumerate(humos)]
    if l.interior:
        aire.append(polvo_en_la_luz(t))
    # Un relleno tenue junto a la cámara, para que ninguna cara se pierda bajo el sombrero
    ojo = np.array(cam.ojo) + (.5, .1, 0)
    lejos = float(np.linalg.norm(ojo - cam.mira))
    luz = np.array(amb.sol) / max(max(amb.sol), .01)
    luces.append((tuple(ojo), tuple((.35 + .65 * luz) * {"tension": .42, "noche": .55}.get(d["tono"], .5)), lejos))
    pulso = 1 + .12 * math.sin(t * 11) * math.sin(t * 4.7) + .06 * math.sin(t * 23)
    amb = amb._replace(puntos=tuple((tuple(p), tuple(x * pulso for x in c), a) for p, c, a in (luces[-1], *luces[:-1], *amb.puntos))[:4],
                       densidad=amb.densidad * {"ventisca": 2.6, "humo": 1.8, "polvo": 1.9, "lluvia": 1.6, "nieve": 1.3}.get(d["clima"], 1))
    aire = np.concatenate(aire)
    lejania = np.linalg.norm(aire[:, :3] - np.array(cam.ojo, "f4"), axis=1)
    return Escena(nodos, amb, cam, aire[np.argsort(-lejania)], (), tachados)


_motores, _actual = {}, [None]


def _motor(w, h):
    if (w, h) not in _motores:
        _motores[w, h] = Motor(w, h)
    return _motores[w, h]


def filmar(c, v, d, t, k, seg, desenfoque=0.):
    """Pinta la escena en el lienzo y devuelve cómo pasar un punto 3D a la pantalla."""
    m = _motor(*((720, 1280) if v.h > v.w else (1280, 720)))
    clave = _suerte(d)
    if _actual[0] != clave:
        for x in _motores.values():
            x.olvidar()
        _actual[0] = clave
    asp = v.w / v.h
    e = montar(d, v.ficha, t, k, seg, asp)
    cam = e.camara if not desenfoque else e.camara._replace(foco=e.camara.foco * (1 - desenfoque), apertura=.8)
    img = np.ascontiguousarray(m.pintar(e.nodos[1:] + e.nodos[:1], e.ambiente, cam, t, e.aire, (v.w, v.h)))
    c.drawImage(skia.Image.fromarray(img, skia.kRGBA_8888_ColorType, copy=False), 0, 0)
    pantalla = lambda p: [((x + 1) * v.w / 2, (1 - y) * v.h / 2) for x, y, _ in proyectar(e.camara, asp, p)]
    return e, pantalla


def _tachar(c, a, b, k):
    x, y, r = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, max(abs(a[0] - b[0]), abs(a[1] - b[1])) / 2
    x0, y0, x1, y1 = x - r, y - r * .8, x + r, y + r * .8
    p = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=22, StrokeCap=skia.Paint.kRound_Cap)
    for i, (xa, xb) in enumerate(((x0, x1), (x1, x0))):
        q = max(0., min(1., k * 2 - i))
        if q:
            for color, ancho in ((0x2A0806, 34), (0xE8392B, 22)):
                p.setColor(rgb(color, 200 if color == 0x2A0806 else 255))
                p.setStrokeWidth(ancho)
                c.drawLine(xa, y0, xa + (xb - xa) * q, y0 + (y1 - y0) * q, p)


def _escena(c, v, p, t, k):
    e, pantalla = filmar(c, v, p["dibujo"], t, k, t - p["ini"])
    for a, b, q in e.tachados:
        _tachar(c, *pantalla([a, b]), q)
    puestos = []
    for nombre, punto, s in e.rotulos:
        ((x, y),) = pantalla([punto])
        ancho = ancho_texto(nombre, 46)
        x, y = max(60 + ancho / 2, min(v.w - 60 - ancho / 2, x)), y - 58
        while any(abs(y - q) < 66 and abs(x - p_) < (ancho + w_) / 2 + 30 for p_, q, w_ in puestos):
            y += 66
        puestos.append((x, y, ancho))
        caja(c, x - ancho / 2 - 20, y - 32, ancho + 40, 64, 14, NOCHE, 175 * s)
        texto(c, nombre, x, y, 46, a=255 * s, sombra=False)


# ---------- Rótulos ----------

def _partir(s, tam, ancho, fina=False):
    r, actual = [], ""
    for p in s.split():
        prueba = f"{actual} {p}".strip()
        if actual and ancho_texto(prueba, tam, fina) > ancho:
            r.append(actual)
            actual = p
        else:
            actual = prueba
    return r + [actual]


def ajustar(s, tam, ancho, lineas):
    """Parte el texto en líneas parejas y lo achica hasta que entre. Devuelve (tamaño, líneas)."""
    while True:
        r = _partir(s, tam, ancho)
        if tam <= 30 or (len(r) <= lineas and max(ancho_texto(x, tam) for x in r) <= ancho):
            break
        tam -= 2
    while len(r) > 1 and len(otra := _partir(s, tam, max(ancho_texto(x, tam) for x in r) - 1)) == len(r):
        if max(ancho_texto(x, tam) for x in otra) >= max(ancho_texto(x, tam) for x in r):
            break
        r = otra
    return tam, r


def frase(s):
    """De mayúsculas a frase normal, sin tocar la letra de cada opción."""
    r = s.lower()
    i = next((i for i, x in enumerate(r) if x.isalpha()), 0)
    r = r[:i] + r[i:i + 1].upper() + r[i + 1:]
    for a in "ab":
        r = r.replace(f"opción {a}", f"opción {a.upper()}")
    return r


def _rotulos(c, v, p, t):
    """Título de la historia, sello de época y dato grande."""
    seg, x, f = t - p["ini"], v.w / 2, v.fmt
    a = suave(seg * 4 + .2)
    if p.get("titulo"):
        nombre, parte = p["titulo"]
        tam, (linea, *_) = ajustar(nombre, 118, 900, 1)
        texto(c, parte, x, f.titulo - 86, 40, fina=True, a=255 * a, aire=9)
        texto(c, linea, x, f.titulo, tam, a=255 * a)
        caja(c, x - 70 * a, f.titulo + tam * .62, 140 * a, 7, 3, NARANJO, 255 * a)
    elif p["sello"]:
        tam = min(33, 33 * 800 / (ancho_texto(p["sello"], 33) + 5 * len(p["sello"])))
        w = ancho_texto(p["sello"], tam) + 5 * len(p["sello"]) + 56
        caja(c, x - w / 2, f.sello - 32, w, 64, 32, AZUL if p["hipotetica"] else NOCHE, (225 if p["hipotetica"] else 165) * a)
        texto(c, p["sello"], x, f.sello, tam, a=255 * a, sombra=False, aire=5)
    if cartel := p["dibujo"].get("cartel"):
        k = suave((seg - .2) * 4)
        tam, lineas = ajustar(cartel, 176, 960, 2)
        with en(c, x, f.cartel, 1.12 - .12 * k):
            for i, s in enumerate(lineas):
                texto(c, s, 0, (i - (len(lineas) - 1) / 2) * tam * 1.05, tam, a=255 * k)


FINO, GRUESO = 62, 88


def _subtitulo(c, v, t):
    """Primera línea fina y segunda gruesa. Lo importante va en una caja naranja."""
    for n, g in enumerate(v.grupos):
        sigue = v.grupos[n + 1][0][1] if n + 1 < len(v.grupos) else math.inf
        fin = sigue if sigue - g[-1][2] < .5 else g[-1][2] + .25
        if not g[0][1] <= t < fin:
            continue
        x, y = v.w / 2, v.fmt.subtitulo
        *antes, (clave, desde, _) = g
        a = suave((t - g[0][1]) * 9 + .25)
        if antes:
            s = " ".join(p for p, *_ in antes)
            texto(c, s, x, y - 47, min(FINO, FINO * 960 / ancho_texto(s, FINO, True)), fina=True, a=255 * a)
        if t >= desde - .04:
            a = suave((t - desde) * 10 + .35)
            tam = min(GRUESO, GRUESO * 900 / ancho_texto(clave, GRUESO))
            y += 45 if antes else 0
            limpia = clave.strip(".,:;¿?¡!…«»\"")
            if limpia.upper() in v.nombres or clave[-1] in ".!?…" or any(q.isdigit() for q in clave):
                w = ancho_texto(clave, tam) + 44
                with en(c, x, y, .94 + .06 * a):
                    caja(c, -w / 2, -tam * .62, w, tam * 1.24, 16, NARANJO, 255 * a)
                    texto(c, clave, 0, 0, tam, a=255 * a, sombra=False)
            else:
                texto(c, clave, x, y, tam, a=255 * a)
        return


_ENLACES = {"a", "al", "con", "de", "del", "el", "en", "es", "la", "las", "lo", "los", "me", "mi", "ni", "no", "o", "para", "por", "que", "se", "si", "sin", "su", "sus", "te", "tu", "tus", "un", "una", "y", "ya"}


def grupos(frases):
    """Junta hasta cinco palabras que caben en dos renglones, sin cruzar de una frase a otra ni terminar en una palabra vacía."""
    r = []
    for palabras in frases:
        g = []
        for i, (p, a, b) in enumerate(palabras):
            g.append((p, a, b))
            largo, ultima = len(" ".join(x[0] for x in g)), i + 1 == len(palabras)
            sigue = 0 if ultima else len(palabras[i + 1][0]) + 1
            if ultima or p[-1] in ".:,;?!…" or ((largo + sigue > 22 or len(g) >= 4) and p.lower() not in _ENLACES) or len(g) >= 6 or largo > 26:
                r.append(g)
                g = []
    return r


# ---------- Tarjetas ----------

OPCION_ANCHO = 640


def _opcion(c, letra, s, y, color, k, activa, apagada):
    if k <= 0:
        return
    a = 255 * suave(k) * (.38 if apagada else 1)
    with en(c, 540, y + 40 * (1 - suave(k)), 1.03 if activa else 1.):
        caja(c, -450, -98, 900, 196, 34, NOCHE, a * .80)
        if activa:
            caja(c, -450, -98, 900, 196, 34, color, a * .30)
        caja(c, -450, -98, 900, 196, 34, color, a, 7)
        c.drawCircle(-352, 0, 62, skia.Paint(AntiAlias=True, Color=rgb(color, a)))
        texto(c, letra, -352, 0, 80, a=a, sombra=False)
        tam, lineas = ajustar(s, 60, OPCION_ANCHO, 3 if len(s) > 34 else 2)
        for i, x in enumerate(lineas):
            texto(c, x, 78, (i - (len(lineas) - 1) / 2) * tam * 1.16, tam, a=a, sombra=False)


def _portada3d(c, v, t, k, desenfoque):
    d = {**v.ficha["portada"], "camara": "acercar", "a_un_lado": True}
    filmar(c, v, d, t, k * .6, 9., desenfoque)


def _tarjeta(c, v, p, t, k):
    seg, marcas = t - p["ini"], [m - p["ini"] for m in p["marcas"]] + [math.inf]
    _portada3d(c, v, t, k, .30)
    c.drawRect(skia.Rect.MakeWH(v.w, v.h), skia.Paint(Color=skia.Color(6, 7, 12, 105)))
    horizontal = v.fmt is HORIZONTAL
    with en(c, v.w / 2, 90 if horizontal else 0, .92 if horizontal else 1):
        c.translate(-540, -300 if horizontal else 0)
        a = suave(seg * 4 + .3)
        tam, lineas = ajustar(frase(p["titulo_tarjeta"]), 98, 900, 2)
        for i, s in enumerate(lineas):
            fina = len(lineas) > 1 and i == 0
            texto(c, s, 540, 500 - (len(lineas) - 1 - i) * 108, tam * (.84 if fina else 1), fina=fina, a=255 * a)
        entrada = (marcas[1], marcas[2]) if p["pregunta"] else (.1, .25)
        fin = (marcas[2], marcas[3]) if p["pregunta"] else (math.inf, math.inf)
        for letra, s, y, color, x, b in zip("AB", v.opciones, (720, 952), (ROJO, AZUL), entrada, fin):
            activa = x <= seg < b if p["pregunta"] else (letra in p["activa"] and seg > .8)
            _opcion(c, letra, s, y, color, (seg - x) * 3.5, activa, not p["pregunta"] and letra not in p["activa"])
        s = suave((seg - (marcas[3] if p["pregunta"] else .5)) * 3)
        if s > 0:
            texto(c, frase(p["pie"]) if p["pregunta"] else p["pie"], 540, 1130 if horizontal else 1190, min(46, 46 * 880 / ancho_texto(p["pie"], 46, True)), fina=True, a=255 * s)


def _portada(c, v, p, t, k):
    _portada3d(c, v, t, k, 0.)
    c.drawRect(skia.Rect.MakeWH(v.w, v.h), skia.Paint(Color=skia.Color(6, 7, 12, 70)))
    a, x = suave((t - p["ini"]) * 3 + .2), v.w / 2
    texto(c, f"HISTORIA {p['numero']}", x, v.h * .30, 44, fina=True, a=255 * a, aire=10)
    tam, lineas = ajustar(p["nombre"], 126, v.w * .8, 2)
    for i, s in enumerate(lineas):
        texto(c, s, x, v.h * .52 + (i - (len(lineas) - 1) / 2) * tam * 1.12, tam, a=255 * a)
    texto(c, p["epoca"], x, v.h * .78, 46, fina=True, a=255 * a)


# ---------- Cuadros ----------

def cuadro(c, v, t):
    """Pinta el instante `t` del video."""
    c.clear(0xFF000000)
    p = v.planos[max((n for n, p in enumerate(v.planos) if p["ini"] <= t + 1e-6), default=0)]
    k = max(0, min(1, (t - p["ini"]) / (p["fin"] - p["ini"])))
    if p["tipo"] == "tarjeta":
        _tarjeta(c, v, p, t, k)
    elif p["tipo"] == "portada":
        _portada(c, v, p, t, k)
    else:
        _escena(c, v, p, t, k)
        _rotulos(c, v, p, t)
    _subtitulo(c, v, t)


def _tramo(v, carpeta, a):
    """Dibuja los cuadros [desde, hasta) y los pasa a FFmpeg sin guardarlos en disco."""
    n, desde, hasta = a
    s = lienzo(v.w, v.h)
    c, salida = s.getCanvas(), Path(carpeta) / f"tramo{n:03}.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{v.w}x{v.h}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-maxrate", "8M", "-bufsize", "16M", "-threads", "1",
                          "-pix_fmt", "yuv420p", str(salida)], stdin=subprocess.PIPE)
    datos = None
    for q in range(desde, hasta):
        c.resetMatrix()
        cuadro(c, v, q / FPS)
        datos = pixeles(s, datos)
        p.stdin.write(datos)
    p.stdin.close()
    if p.wait():
        raise RuntimeError(f"FFmpeg falló en el tramo {n}")
    return salida


def dibujar(v, total, carpeta):
    """Reparte los cuadros entre los núcleos. Devuelve los trozos de video, en orden."""
    nucleos = os.cpu_count() or 2
    n = max(1, min(nucleos * 3, total // 20))
    cortes = [round(total * i / n) for i in range(n + 1)]
    with get_context("spawn").Pool(min(nucleos, n)) as grupo:
        return grupo.map(partial(_tramo, v, str(carpeta)), list(zip(range(n), cortes, cortes[1:])), 1)


# ---------- Revisión ----------

def hoja(ep, ficha, salida):
    """Una viñeta numerada por escena de las tres partes, para revisar los dibujos de un vistazo."""
    escenas = [e for p in ("parte_1", "parte_2_real", "parte_2_alternativa") for e in ep[p]["escenas"]]
    col, ancho, alto, z = 5, 324, 600, .29
    s = lienzo(col * ancho, -(-len(escenas) // col) * alto)
    c = s.getCanvas()
    c.clear(0xFF17130F)
    v = Video(W, H, ficha["dibujo"], (), [], [], frozenset())
    for i, e in enumerate(escenas):
        with en(c, i % col * ancho + 6, i // col * alto + 40, z):
            c.clipRect(skia.Rect.MakeWH(W, H))
            p = {"tipo": "escena", "dibujo": e["dibujo"], "ini": 0, "fin": 3, "sello": "", "hipotetica": e["hipotetica"]}
            _escena(c, v, p, 2.4, .8)
            _rotulos(c, v, p, 2.4)
        texto(c, str(i + 1), i % col * ancho + 30, i // col * alto + 20, 34, sombra=False)
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    s.makeImageSnapshot().save(str(salida), skia.kJPEG, 88)
    return salida
