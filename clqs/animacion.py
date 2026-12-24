"""Pone en escena el guion: coloca personajes y objetos, mueve la cámara y dibuja cada cuadro del video."""
import math
import os
import subprocess
from functools import lru_cache, partial
from multiprocessing import get_context
from pathlib import Path
from typing import NamedTuple

import numpy as np
import skia

from . import personajes
from .dibujo import AMARILLO, AZUL, BLANCO, H, NARANJO, W, ancho_texto, caja, circulo, claro, en, etiqueta, forma, fuente, lienzo, linea, oscuro, pixeles, relleno, rgb, salto, suave, texto, trazo
from .escenarios import CLIMAS, LUGARES, TONOS, mapa
from .objetos import OBJETOS

FPS = 30
CRUCE = .2  # segundos de fundido entre planos
NOMBRE = 0xFF5A4D


class Formato(NamedTuple):
    """Tamaño del video y lugar de cada rótulo."""
    w: int
    h: int
    subtitulo: int   # altura del subtítulo
    sello: int       # altura del rótulo superior
    icono: int       # altura de los iconos y del cartel


VERTICAL = Formato(W, H, 1290, 255, 540)
HORIZONTAL = Formato(1920, 1080, 940, 84, 300)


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
    y: float
    escala: float
    mira: float
    fase: float
    datos: dict


class Cosa(NamedTuple):
    nombre: str
    x: float
    escala: float


_FILAS = {  # grupo solo: (x, y, escala), de atrás hacia delante
    2: ((290, 1760, .85), (800, 1760, .85)),
    3: ((215, 1690, .72), (865, 1690, .72), (540, 1790, .82)),
    4: ((165, 1560, .6), (915, 1560, .6), (345, 1740, .75), (745, 1740, .75)),
    5: ((150, 1520, .58), (930, 1520, .58), (330, 1650, .69), (755, 1650, .69), (543, 1780, .8)),
}


def _filas_atras(n):
    """Grupo que acompaña a alguien principal: queda detrás y más pequeño."""
    return [(130 + 820 * i / max(1, n - 1), 1500 + 50 * (i % 2), .54) for i in range(n)]


def colocar(d, ficha, horizontal):
    """Sitio de cada personaje y objeto. Devuelve ([Figura], [Cosa])."""
    abre = 1.45 if horizontal else 1
    grupos = [p for p in d["personajes"] if "grupo" in ficha["elenco"][p["quien"]]]
    solos = [p for p in d["personajes"] if p not in grupos]
    objetos, figuras = d["objetos"], []
    sitios = {0: (), 1: ((300 if (objetos and not grupos) or d.get("a_un_lado") else 540, 1800, 1.),), 2: ((285, 1800, .95), (800, 1800, .95)),
              3: ((205, 1800, .8), (875, 1800, .8), (540, 1830, .84))}[len(solos)]
    for p in grupos:
        gente = personajes.grupo(ficha["elenco"][p["quien"]])
        con_barco = any(OBJETOS[o].capa == "agua" for o in objetos)
        filas = _filas_atras(len(gente)) if solos else [(x, y + 350, .5) for x, y, _ in _filas_atras(len(gente))] if con_barco else _FILAS[len(gente)]
        if len(solos) == 1:
            sitios = ((740, 1810, .98),)
            filas = [(80 + (x - 130) * .56, y, s) for x, y, s in filas]
        for i, (q, (x, y, s)) in enumerate(zip(gente, filas)):
            figuras.append(Figura(q, 540 + (x - 540) * abre, y, s, .5 if x < 540 else -.5, i * 1.7, p))
    for i, (p, (x, y, s)) in enumerate(zip(solos, sitios)):
        lado = 0 if x == 540 else (.8 if x < 540 else -.8)
        figuras.append(Figura(personajes.crear(ficha["elenco"][p["quien"]]), 540 + (x - 540) * abre, y, s, lado, 2.3 * i, p))
    cosas = []
    for i, nombre in enumerate(objetos):
        o = OBJETOS[nombre]
        if len(objetos) == 2:
            x, sitio = ((270, 800)[i], 510)
        elif len(solos) == 1 and not grupos:
            x, sitio = 730, 640 if o.capa == "suelo" else 700
        else:
            x, sitio = 540, 960
        if horizontal:
            sitio *= 1.3
        cosas.append(Cosa(nombre, 540 + (x - 540) * abre, min(1., sitio / o.ancho)))
    return figuras, cosas


def _camara(c, v, d, k):
    """Movimiento lento de cámara. Las posiciones están en unidades del dibujo vertical."""
    k = suave(k)
    horizontal = v.fmt is HORIZONTAL
    if d["lugar"] == "mapa":
        z, x, y = (.74, 540, 830) if horizontal else (1., 540, 960)
        z *= 1 + .05 * k
    else:
        base, y = (.86, 1262) if horizontal else (1., 960)
        x, z = 540, 1.
        if d["camara"] in ("acercar", "alejar"):
            z = 1 + .2 * (k if d["camara"] == "acercar" else 1 - k)
            y += 0 if horizontal else 420 * (z - 1)
        elif d["camara"] in ("izquierda", "derecha"):
            z, lado = 1.1, 1 if d["camara"] == "derecha" else -1
            x += 48 * lado * (2 * k - 1)
        z *= base
    c.translate(v.w / 2, v.h / 2)
    c.scale(z, z)
    c.translate(-x, -y)


def _en_mano(nombre, t):
    return lambda c: OBJETOS[nombre].dibujar(c, t)


def _escena(c, v, d, t, k, baja=0):
    """Lugar, objetos, personajes y clima. `t` es el tiempo del video y `k`, el avance del plano de 0 a 1."""
    c.save()
    c.translate(0, baja)
    _camara(c, v, d, k)
    if d["lugar"] == "mapa":
        mapa(c, t, k, v.ficha["puntos"], d["ruta"])
    else:
        lugar = LUGARES[d["lugar"]]
        lugar.dibujar(c, t)
        figuras, cosas = colocar(d, v.ficha, v.fmt is HORIZONTAL)
        for capa in ("agua", "suelo"):
            for i, o in enumerate(cosas):
                if OBJETOS[o.nombre].capa == capa:
                    with en(c, o.x, getattr(lugar, capa), o.escala):
                        extra = {"nombre": v.ficha["barco"]} if capa == "agua" and "barco" in v.ficha and not d.get("sin_nombre") else {}
                        OBJETOS[o.nombre].dibujar(c, t + i, **extra)
            if capa == "agua" and lugar.frente:
                lugar.frente(c, t)
        for f in sorted(figuras, key=lambda f: f.y):
            habla = .5 + .5 * math.sin(t * 15 + f.fase) if f.datos["gesto"] == "habla" and (t * 1.2 + f.fase) % 1 < .8 else 0
            girar = f.datos["gesto"] == "señala" and f.x > 540  # señala hacia el centro
            with en(c, f.x, 0, 1, 0, -1 if girar else 1):
                personajes.persona(c, f.persona, 0, f.y, f.escala, t, f.datos["gesto"], f.datos["cara"], -f.mira if girar else f.mira or .4 * math.sin(t * 1.2),
                                   habla, f.fase, _en_mano(f.datos["lleva"], t) if f.datos.get("lleva") else None)
    c.restore()
    CLIMAS[d["clima"]](c, t)
    if tono := TONOS[d["tono"]]:
        c.drawRect(skia.Rect.MakeWH(v.w, v.h), skia.Paint(Color=rgb(tono[0], int(255 * tono[1])), BlendMode=skia.BlendMode.kMultiply))


@lru_cache(2)
def _borde_oscuro(w, h):
    return skia.GradientShader.MakeRadial(skia.Point(w / 2, h * .47), math.hypot(w, h) * .57, [rgb(0, 0), rgb(0, 0), rgb(0x05070C, 180)], [0, .5, 1])


# ---------- Rótulos ----------

def _partir(s, tam, ancho):
    r, actual = [], ""
    for p in s.split():
        prueba = f"{actual} {p}".strip()
        if actual and ancho_texto(prueba, tam) > ancho:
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


def _rotulos(c, v, p, t):
    """Título de la historia, sello de época, iconos y cartel."""
    seg, x = t - p["ini"], v.w / 2
    f = v.fmt
    if p.get("titulo"):
        nombre, parte = p["titulo"]
        tam, (linea1, *_) = ajustar(nombre, 120, 900, 1)
        texto(c, linea1, x, f.sello + 45, tam, AMARILLO, 20)
        etiqueta(c, parte, x, f.sello + 157, 54)
    elif p["sello"]:
        color = 0x3E6FA8 if p["hipotetica"] else 0x2B2D34
        tam = min(46, 46 * 860 / ancho_texto(p["sello"], 46))
        etiqueta(c, p["sello"], x, f.sello, tam, color, 0)
    d = p["dibujo"]
    y = f.icono + (60 if p.get("titulo") else 0)
    iconos = d.get("iconos") or []
    for i, icono in enumerate(iconos):
        s = salto((seg - .15 - .45 * i) * 3.2)
        if s > 0:
            with en(c, x + 310 * (i - (len(iconos) - 1) / 2), y + 8 * math.sin(t * 3 + i), 1.1 * s):
                _vineta(c, icono, t)
    if d.get("cartel"):
        tam, lineas = ajustar(d["cartel"], 170, 940, 2)
        for i, s in enumerate(lineas):
            texto(c, s, x, y + (i - (len(lineas) - 1) / 2) * tam, tam, AMARILLO, 24, -3, salto((seg - .2 - .1 * i) * 3.2))


def _vineta(c, icono, t):
    o = OBJETOS[icono["objeto"]]
    forma(c, circulo(0, 0, 124), 0xF1E8D2, 9)
    r = _medida(icono["objeto"])
    with en(c, 0, 0, min(160 / r.width(), 160 / r.height())):
        c.translate(-r.centerX(), -r.centerY())
        o.dibujar(c, t)
    if icono["tachado"]:
        linea(c, [(-84, -84), (84, 84)], 30)
        linea(c, [(-84, -84), (84, 84)], 18, 0xD8352D)
        trazo(c, circulo(0, 0, 121), 16, 0xD8352D)
        trazo(c, circulo(0, 0, 133), 6)


@lru_cache(None)
def _medida(nombre):
    """Rectángulo que ocupa un objeto, para centrarlo en su viñeta."""
    s = lienzo(600, 600)
    c = s.getCanvas()
    c.translate(300, 300)
    OBJETOS[nombre].dibujar(c, 0)
    ys, xs = np.nonzero(pixeles(s)[..., 3] > 128)
    return skia.Rect.MakeLTRB(xs.min() - 300, ys.min() - 300, xs.max() - 299, ys.max() - 299)


def _subtitulo(c, v, t):
    for n, g in enumerate(v.grupos):
        sigue = v.grupos[n + 1][0][1] if n + 1 < len(v.grupos) else math.inf
        fin = sigue if sigue - g[-1][2] < .4 else g[-1][2] + .15
        if not g[0][1] <= t < fin:
            continue
        f = fuente(86)
        hueco, anchos = f.measureText(" "), [f.measureText(p) for p, *_ in g]
        total = sum(anchos) + hueco * (len(g) - 1)
        x = -total / 2
        with en(c, v.w / 2, v.fmt.subtitulo, min(1, 940 / total) * (.9 + .1 * salto((t - g[0][1]) * 8))):
            for (p, a, _), ancho in zip(g, anchos):
                dicha = NOMBRE if p.strip(".,:;¿?¡!…«»") in v.nombres else AMARILLO
                texto(c, p, x + ancho / 2, 0, 86, dicha if t >= a else BLANCO, 17)
                x += ancho + hueco
        return


def grupos(frases):
    """Junta palabras en renglones de hasta 17 letras, que no cruzan de una frase a otra."""
    r = []
    for palabras in frases:
        g = []
        for p, a, b in palabras:
            p = p.upper()
            if g and len(" ".join([x[0] for x in g] + [p])) > 17:
                r.append(g)
                g = []
            g.append((p, a, b))
            if p[-1] in ".:,;?…":
                r.append(g)
                g = []
        if g:
            r.append(g)
    return r


# ---------- Tarjetas ----------

OPCION_ANCHO, OPCION_ANCHO_PCT = 590, 400  # sitio del texto, sin y con porcentaje al lado


def _opcion(c, letra, s, y, color, escala, activa, pct):
    if escala <= 0:
        return
    with en(c, 540, y, escala * (1.05 if activa else 1), -1.5 if letra == "A" else 1.5):
        relleno(c, caja(-400, -88, 820, 196, 26), 0, 120)
        marco = caja(-410, -100, 820, 196, 26)
        if pct is None:
            forma(c, marco, color, 9)
        else:  # la parte pintada es el porcentaje de votos
            c.save()
            c.clipPath(marco, skia.ClipOp.kIntersect, True)
            relleno(c, marco, oscuro(color, .55))
            relleno(c, caja(-410, -100, 820 * pct / 100, 196), claro(color, .06))
            c.restore()
            trazo(c, marco, 9)
            texto(c, f"{pct} %", 292, -4, 88, BLANCO, 14)
        texto(c, letra, -325, -4, 150, BLANCO, 16)
        tam, lineas = ajustar(s.upper(), 66, OPCION_ANCHO if pct is None else OPCION_ANCHO_PCT, 3 if len(s) > 26 else 2)
        for i, x in enumerate(lineas):
            texto(c, x, 78 if pct is None else -30, (i - (len(lineas) - 1) / 2) * tam * 1.08 - 2, tam, BLANCO, 11)


def _fondo(c, v, t, k):
    """La portada de la ficha, corrida para que las tarjetas no tapen al protagonista."""
    horizontal = v.fmt is HORIZONTAL
    _escena(c, v, {**v.ficha["portada"], "camara": "acercar", "a_un_lado": horizontal}, t, k * .5, 0 if horizontal else 400)


def _tarjeta(c, v, p, t, k):
    seg, marcas, pcts = t - p["ini"], [m - p["ini"] for m in p["marcas"]] + [math.inf], p["pcts"]
    _fondo(c, v, t, k)
    c.drawRect(skia.Rect.MakeWH(v.w, v.h), skia.Paint(Color=skia.Color(8, 10, 18, 80)))
    _acabado(c, v)
    horizontal = v.fmt is HORIZONTAL
    centro = 1270 if horizontal else 540
    with en(c, centro, 500 if horizontal else 0, 1.12 if horizontal else 1):
        c.translate(-540, -640 if horizontal else 0)
        tam, lineas = ajustar(p["titulo_tarjeta"], 104, 900, 2)
        for i, s in enumerate(lineas):
            texto(c, s, 540, 440 - (len(lineas) - 1 - i) * 108, tam, AMARILLO, 20, escala=salto(seg * 3 + .35 - .2 * i))
        entrada = (marcas[1], marcas[2]) if p["pregunta"] else (.1, .25)
        fin = (marcas[2], marcas[3]) if p["pregunta"] else (math.inf, math.inf)
        for letra, s, y, color, a, b in zip("AB", v.opciones, (640, 875), (NARANJO, AZUL), entrada, fin):
            activa = a <= seg < b if p["pregunta"] else (letra in p["activa"] and seg > .8)
            if not p["pregunta"] and letra not in p["activa"] and not pcts:
                color = oscuro(color, .6)
            _opcion(c, letra, s, y, color, salto((seg - a) * 3), activa, pcts and pcts[letra])
    s = salto((seg - (marcas[3] if p["pregunta"] else .5)) * 3)
    if s > 0:
        tam = min(56, 56 * 860 / ancho_texto(p["pie"], 56))
        etiqueta(c, p["pie"], centro, 1010 if horizontal else 1500, tam, escala=s)


def _portada(c, v, p, t, k):
    _escena(c, v, {**v.ficha["portada"], "camara": "acercar"}, t, k)
    c.drawRect(skia.Rect.MakeWH(v.w, v.h), skia.Paint(Color=skia.Color(8, 10, 18, 95)))
    _acabado(c, v)
    seg, x = t - p["ini"], v.w / 2
    etiqueta(c, f"HISTORIA {p['numero']}", x, v.h * .3, 76, escala=salto(seg * 3 + .3))
    tam, lineas = ajustar(p["nombre"].upper(), 130, v.w * .8, 2)
    for i, s in enumerate(lineas):
        texto(c, s, x, v.h * .52 + (i - (len(lineas) - 1) / 2) * tam * 1.1, tam, AMARILLO, 24, escala=salto(seg * 3 - .1 * i))
    texto(c, p["epoca"], x, v.h * .78, 54, BLANCO, 12)


# ---------- Cuadros ----------

def _acabado(c, v):
    c.drawRect(skia.Rect.MakeWH(v.w, v.h), skia.Paint(Shader=_borde_oscuro(v.w, v.h)))


def _plano(c, v, p, t):
    k = max(0, min(1, (t - p["ini"]) / (p["fin"] - p["ini"])))
    if p["tipo"] == "tarjeta":
        return _tarjeta(c, v, p, t, k)
    if p["tipo"] == "portada":
        return _portada(c, v, p, t, k)
    _escena(c, v, p["dibujo"], t, k)
    _acabado(c, v)
    _rotulos(c, v, p, t)


def cuadro(c, v, t):
    """Pinta el instante `t` del video."""
    c.clear(0xFF000000)
    i = max((n for n, p in enumerate(v.planos) if p["ini"] <= t + 1e-6), default=0)
    dt = t - v.planos[i]["ini"]
    if i and dt < CRUCE:
        _plano(c, v, v.planos[i - 1], t)
        c.saveLayerAlpha(None, int(255 * suave(dt / CRUCE)))
        _plano(c, v, v.planos[i], t)
        c.restore()
    else:
        _plano(c, v, v.planos[i], t)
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
            _plano(c, v, {"tipo": "escena", "dibujo": e["dibujo"], "ini": 0, "fin": 3, "sello": "", "hipotetica": e["hipotetica"]}, 2.4)
        texto(c, str(i + 1), i % col * ancho + 40, i // col * alto + 30, 44, AMARILLO, 8)
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    s.makeImageSnapshot().save(str(salida), skia.kJPEG, 88)
    return salida
