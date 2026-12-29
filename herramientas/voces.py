"""Diseña una voz nueva con Qwen3-TTS (Apache 2.0) y narra una muestra con ella. Uso: python herramientas/voces.py NOMBRE

La referencia se crea una vez a partir de una descripción: no copia la voz de ninguna persona.
"""
import gc
import json
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

ESTILO = (" Native speaker with a neutral Latin American Spanish accent. Energetic and engaging storyteller of true history: quick pace, "
          "playful suspense, clear emphasis on key words, confident and lively, never shouting. Clear diction, studio quality.")
VOCES = {
    "hombre-cercano": "Adult man, 32 years old, low-pitched natural chest voice, warm and friendly." + ESTILO,
    "hombre-profundo": "Adult man, 45 years old, deep baritone with a low pitch, slightly raspy, adventurous." + ESTILO,
    "ryan": "Energetic and engaging storyteller, quick pace, suspense, strong emphasis on key words, natural low pitch, not shouting.",
    "mujer-cercana": "Adult woman, 30 years old, medium-low natural pitch, warm and witty." + ESTILO,
}
TONO = {"mujer-cercana": (165, 245)}  # Hz: fuera de ese rango suena a grito o a otra edad
REFERENCIA = "Son cinco mil soldados contra un puñado de valientes, y solo queda una salida. ¿Te atreverías a cruzar?"


def tono(a, hz):
    """Altura mediana de la voz, en Hz."""
    n, r = int(.04 * hz), []
    for i in range(0, len(a) - n, n // 2):
        x = a[i:i + n] * np.hanning(n)
        if (x ** 2).mean() > 1e-4:
            c = np.fft.irfft(abs(np.fft.rfft(x, 2 * n)) ** 2)
            k = int(hz / 400) + c[int(hz / 400):int(hz / 70)].argmax()
            r += [hz / k] if c[k] > .45 * c[0] else []
    return float(np.median(r)) if r else 0


def disenar(nombre):
    ryan = nombre == "ryan"
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-" + ("CustomVoice" if ryan else "VoiceDesign"), device_map="cpu", dtype=torch.bfloat16)
    abajo, arriba = TONO.get(nombre, (95, 185))
    mejor = None
    for semilla in range(1, 5):
        torch.manual_seed(semilla)
        t = time.time()
        comun = {"text": REFERENCIA, "language": "Spanish", "instruct": VOCES[nombre]}
        a, hz = m.generate_custom_voice(speaker="Ryan", **comun) if ryan else m.generate_voice_design(**comun)
        f = tono(a[0], hz)
        print(f"diseño {semilla}: {f:.0f} Hz, {len(a[0]) / hz:.1f} s de audio en {time.time() - t:.0f} s", flush=True)
        lejos = max(0, abajo - f, f - arriba)
        if mejor is None or lejos < mejor[0]:
            mejor = (lejos, a[0], hz)
        if not lejos:
            break
    return mejor[1:]


def oir(ruta):
    from faster_whisper import WhisperModel
    a, hz = sf.read(ruta, dtype="float32")
    a = np.interp(np.arange(0, len(a) / hz, 1 / 16000), np.arange(len(a)) / hz, a).astype("float32")
    partes, _ = WhisperModel("small", device="cpu", compute_type="int8").transcribe(a, language="es")
    return " ".join(p.text.strip() for p in partes)


def main(nombre):
    salida = Path("salida")
    salida.mkdir(exist_ok=True)
    ref, hz = disenar(nombre)
    sf.write(salida / f"ref-{nombre}.wav", ref, hz)
    gc.collect()
    ep = json.loads(Path("datos/episodios/rancagua-1814.json").read_text(encoding="utf-8"))
    textos = [e["texto_voz"] for e in ep["parte_1"]["escenas"]] + ep["parte_1"]["cierre_votacion"]
    t = time.time()
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-0.6B-Base", device_map="cpu", dtype=torch.float32)
    molde = m.create_voice_clone_prompt(ref_audio=(ref, hz), ref_text=REFERENCIA)
    print(f"carga: {time.time() - t:.0f} s", flush=True)
    t, trozos = time.time(), []
    for x in textos:
        s, hz = m.generate_voice_clone(text=x, language="Spanish", voice_clone_prompt=molde)
        print(f"{len(s[0]) / hz:5.1f} s  {x}", flush=True)
        trozos += [s[0], np.zeros(int(.12 * hz), "float32")]
    audio = np.concatenate(trozos)
    sf.write(salida / f"voz-{nombre}.wav", audio, hz)
    print(f"narración: {len(audio) / hz:.1f} s de audio en {time.time() - t:.0f} s, {tono(audio, hz):.0f} Hz")
    print("se entiende:", oir(salida / f"voz-{nombre}.wav"))


if __name__ == "__main__":
    main(sys.argv[1])
