"""Voz en off, dentro del propio equipo.

Si existe marca/voz.wav, narra Qwen3-TTS con ese molde: una voz inventada con herramientas/voces.py, que no copia a nadie.
Si no existe, o si falla, narra Kokoro-82M.
"""
import logging
import subprocess
from functools import lru_cache

import numpy as np

from . import datos
from .datos import CONFIG, RAIZ
from .red import pedir

BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
ARCHIVOS = ("kokoro-v1.0.int8.onnx", "voices-v1.0.bin")
PAUSA = 0.28
PAUSA_MOLDE = 0.18  # la voz nueva ya respira al final de cada frase
INTENTOS = 4
SIN_PAUSAS = "silenceremove=stop_periods=-1:stop_duration=0.4:stop_silence=0.35:stop_threshold=-38dB"
log = logging.getLogger("clqs")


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


def _recortar(s, texto):
    """Quita el silencio de los extremos."""
    sonido = np.flatnonzero(np.abs(s) > 0.01)
    if not len(sonido):
        raise RuntimeError(f"La voz no generó sonido para: {texto!r}")
    return s[sonido[0]:sonido[-1] + 1]


def decir(texto):
    """Una frase con Kokoro: (muestras, frecuencia)."""
    s, hz = modelo().create(texto, voice=CONFIG["voz"], speed=CONFIG["velocidad_voz"], lang="es-419")
    return _recortar(s, texto), hz


@lru_cache(1)
def _molde():
    import torch
    from qwen_tts import Qwen3TTSModel
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-0.6B-Base", device_map="cpu", dtype=torch.float32)
    texto = (datos.RAIZ / "marca/voz.txt").read_text(encoding="utf-8").strip()
    return m, m.create_voice_clone_prompt(ref_audio=str(datos.RAIZ / "marca/voz.wav"), ref_text=texto)


def decir_molde(texto, intento):
    """Una frase con la voz del canal: (muestras, frecuencia)."""
    import torch
    m, prompt = _molde()
    torch.manual_seed(intento + 1)
    s, hz = m.generate_voice_clone(text=texto, language="Spanish", voice_clone_prompt=prompt, max_new_tokens=200)
    return _recortar(s[0], texto), hz


def _acelerar(s, hz):
    """Acorta las pausas largas y habla más rápido, sin cambiar el tono."""
    crudo = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(hz), "-ac", "1", "-i", "-", "-af", f"{SIN_PAUSAS},atempo={CONFIG['ritmo_molde']}",
                            "-f", "f32le", "-"], input=np.asarray(s, "<f4").tobytes(), capture_output=True, check=True).stdout
    return np.frombuffer(crudo, "<f4")


def _con_molde(texto):
    """A veces este modelo repite o corta una frase: se nota en lo que dura, y se vuelve a pedir."""
    for n in range(INTENTOS):
        s, hz = decir_molde(texto, n)
        if .035 <= len(s) / hz / (len(texto) + 6) <= .13:
            return _acelerar(s, hz), hz
        log.warning("Voz: %.1f s para %r, la repito", len(s) / hz, texto)
    raise RuntimeError(f"La voz nueva no dice bien: {texto!r}")


def narrar(textos):
    """Une las frases. Devuelve (muestras, frecuencia, [(inicio, duración de la voz, duración del plano)])."""
    if (datos.RAIZ / "marca/voz.wav").exists():
        try:
            return _unir([_con_molde(t) for t in textos], PAUSA_MOLDE)
        except Exception as e:  # memoria, descarga o modelo: es mejor publicar con la voz de siempre que no publicar
            log.warning("Voz nueva no disponible, narra la de siempre: %s", str(e)[:200])
        finally:
            _molde.cache_clear()  # ocupa memoria que hace falta para dibujar
    return _unir([decir(t) for t in textos], PAUSA)


def _unir(frases, pausa):
    trozos, tiempos, t = [], [], 0.0
    for s, hz in frases:
        silencio = np.zeros(int(pausa * hz), s.dtype)
        voz, plano = len(s) / hz, (len(s) + len(silencio)) / hz
        tiempos.append((t, voz, plano))
        trozos += [s, silencio]
        t += plano
    return np.concatenate(trozos), hz, tiempos
