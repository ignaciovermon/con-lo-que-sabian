"""Voz en off con Kokoro-82M, dentro del propio equipo."""
from functools import lru_cache

import numpy as np

from .datos import CONFIG, RAIZ
from .red import pedir

BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
ARCHIVOS = ("kokoro-v1.0.int8.onnx", "voices-v1.0.bin")
PAUSA = 0.28


@lru_cache(1)
def modelo():
    from kokoro_onnx import Kokoro
    carpeta = RAIZ / "modelos"
    carpeta.mkdir(exist_ok=True)
    for nombre in ARCHIVOS:
        if not (carpeta / nombre).exists():
            temporal = carpeta / (nombre + ".tmp")
            temporal.write_bytes(pedir("GET", BASE + nombre, timeout=300).content)
            temporal.replace(carpeta / nombre)
    return Kokoro(*(str(carpeta / a) for a in ARCHIVOS))


def decir(texto):
    """Devuelve (muestras, frecuencia) sin silencio en los extremos."""
    s, hz = modelo().create(texto, voice=CONFIG["voz"], speed=CONFIG["velocidad_voz"], lang="es-419")
    sonido = np.flatnonzero(np.abs(s) > 0.01)
    if not len(sonido):
        raise RuntimeError(f"Kokoro no generó sonido para: {texto!r}")
    return s[sonido[0]:sonido[-1] + 1], hz


def narrar(textos):
    """Une las frases. Devuelve (muestras, frecuencia, [(inicio, duración de la voz, duración del plano)])."""
    trozos, tiempos, t = [], [], 0.0
    for texto in textos:
        s, hz = decir(texto)
        silencio = np.zeros(int(PAUSA * hz), s.dtype)
        voz, plano = len(s) / hz, (len(s) + len(silencio)) / hz
        tiempos.append((t, voz, plano))
        trozos += [s, silencio]
        t += plano
    return np.concatenate(trozos), hz, tiempos
