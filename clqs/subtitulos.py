"""Subtítulos .ass palabra por palabra.

Cada escena se sincroniza por separado y su inicio es exacto (sale del audio generado), así que un
error de reconocimiento nunca se arrastra al resto del video.
"""
import logging
import os
import re
import subprocess
import unicodedata
from difflib import SequenceMatcher
from functools import lru_cache
from typing import NamedTuple

import numpy as np

from .datos import CONFIG

log = logging.getLogger("clqs")
TINTA, HUESO, AMBAR, HIELO = (14, 17, 22), (242, 233, 216), (242, 169, 59), (126, 200, 212)
W, H = 1080, 1920


class Formato(NamedTuple):
    """Tamaño del video y lugar del subtítulo y del sello."""
    w: int
    h: int
    sub: tuple
    sub_tam: int
    sello: tuple
    sello_tam: int


VERTICAL = Formato(W, H, (525, 1370), 104, (104, 284), 50)
HORIZONTAL = Formato(1920, 1080, (960, 930), 88, (90, 74), 46)


def normal(palabra):
    t = unicodedata.normalize("NFD", palabra.lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in t if not unicodedata.combining(c)))


def alinear(origen, destino, inicio, fin):
    """Tiempos para `destino` a partir de `origen` [(palabra, ini, fin)]. Lo que no coincide se reparte por largo."""
    n, previo, marcas = len(destino), inicio, [None] * len(destino)
    comparador = SequenceMatcher(None, [normal(p[0]) for p in origen], [normal(p) for p in destino], autojunk=False)
    for i, j, largo in comparador.get_matching_blocks():
        for k in range(largo):
            a = min(max(origen[i + k][1], previo), fin)
            b = min(max(origen[i + k][2], a), fin)
            marcas[j + k], previo = (a, b), b
    i = 0
    while i < n:
        if marcas[i]:
            i += 1
            continue
        j = i
        while j < n and not marcas[j]:
            j += 1
        a = marcas[i - 1][1] if i else inicio
        b = marcas[j][0] if j < n else fin
        pesos = [len(p) + 2 + 4 * p.endswith((".", ",", "?", "…")) for p in destino[i:j]]
        for k in range(i, j):
            marcas[k] = (a + (b - a) * sum(pesos[:k - i]) / sum(pesos), a + (b - a) * sum(pesos[:k - i + 1]) / sum(pesos))
        i = j
    return marcas


def tiempos(oidas, voz, pantalla, inicio, fin):
    """Tiempos de cada palabra en pantalla. Si se reconoció menos de la mitad de la frase, los estima."""
    palabras = voz.split()
    comunes = SequenceMatcher(None, [normal(o[0]) for o in oidas], [normal(p) for p in palabras], autojunk=False)
    aciertos = sum(b.size for b in comunes.get_matching_blocks())
    if aciertos < len(palabras) / 2:
        if oidas:
            log.warning("Subtítulo estimado, solo %d de %d palabras reconocidas: %s", aciertos, len(palabras), voz)
        oidas = []
    dichas = [(p, *t) for p, t in zip(palabras, alinear(oidas, palabras, inicio, fin))]
    return alinear(dichas, pantalla.split(), inicio, fin)


@lru_cache(1)
def _whisper():
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")  # sin esto, una descarga caída reintenta durante minutos
    from faster_whisper import WhisperModel
    from .datos import RAIZ
    return WhisperModel(CONFIG["modelo_whisper"], device="cpu", compute_type="int8", download_root=str(RAIZ / "modelos"))


def escuchar(wav):
    """Palabras reconocidas [(palabra, ini, fin)]. Si el modelo falla, devuelve [] y se usan estimaciones."""
    try:
        crudo = subprocess.run(["ffmpeg", "-v", "error", "-i", str(wav), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
                               capture_output=True, check=True).stdout
        partes, _ = _whisper().transcribe(np.frombuffer(crudo, "float32"), language="es", word_timestamps=True)
        return [(p.word.strip(), p.start, p.end) for s in partes for p in s.words]
    except Exception as e:  # red, memoria o modelo: el video sale igual con tiempos estimados
        log.warning("Reconocimiento no disponible, subtítulos estimados: %s", str(e)[:200])
        return []


def agrupar(palabras):
    grupos, g = [], []
    for i, p in enumerate(palabras):
        if g and sum(len(palabras[j]) + 1 for j in g) + len(p) > 20:
            grupos.append(g)
            g = []
        g.append(i)
        if len(g) == 4 or p.endswith((".", ",", ":", "?", "…")):
            grupos.append(g)
            g = []
    return grupos + [g] if g else grupos


def reloj(s):
    c = round(s * 100)
    return f"{c // 360000}:{c // 6000 % 60:02}:{c // 100 % 60:02}.{c % 100:02}"


def _color(c):
    return "&H00%02X%02X%02X&" % c[::-1]


def _limpio(t):
    return t.replace("\\", "/").replace("{", "(").replace("}", ")")


def ass(lineas, sellos, fmt=VERTICAL):
    """lineas: [(texto en pantalla, [(ini, fin) por palabra])]. sellos: [(texto, ini, fin, hipotético)]."""
    c = {k: _color(v).rstrip("&") for k, v in (("t", TINTA), ("h", HUESO), ("a", AMBAR), ("i", HIELO))}
    cab = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {fmt.w}
PlayResY: {fmt.h}
WrapStyle: 2

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,BackColour,Bold,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV
Style: Sub,Barlow Condensed,{fmt.sub_tam},{c['h']},{c['t']},{c['t']},1,1,7,0,5,90,120,0
Style: Sello,Barlow Condensed,{fmt.sello_tam},{c['t']},{c['a']},{c['a']},1,3,14,0,7,0,0,0
Style: SelloHip,Barlow Condensed,{fmt.sello_tam},{c['t']},{c['i']},{c['i']},1,3,14,0,7,0,0,0

[Events]
Format: Layer,Start,End,Style,Text
"""
    ev = [f"Dialogue: 1,{reloj(a)},{reloj(b)},{'SelloHip' if hip else 'Sello'},{{\\pos({fmt.sello[0]},{fmt.sello[1]})}}{_limpio(t)}"
          for t, a, b, hip in sellos]
    for texto, marcas in lineas:
        pal = [_limpio(p) for p in texto.split()]
        for g in agrupar(pal):
            for i in g:
                hasta = marcas[i + 1][0] if i + 1 < len(pal) else marcas[i][1]
                t = " ".join(f"{{\\c{_color(AMBAR)}}}{pal[j]}{{\\c{_color(HUESO)}}}" if j == i else pal[j] for j in g)
                if hasta > marcas[i][0]:
                    ev.append(f"Dialogue: 0,{reloj(marcas[i][0])},{reloj(hasta)},Sub,{{\\pos({fmt.sub[0]},{fmt.sub[1]})}}{t}")
    return cab + "\n".join(ev) + "\n"
