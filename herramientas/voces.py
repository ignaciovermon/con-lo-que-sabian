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

ESTILO = ("Neutral Latin American Spanish accent, native speaker. Very energetic, lively storyteller for short viral history videos: "
          "fast pace, big pitch variation, suspense, strong emphasis on key words, smiling and full of excitement. Clear diction, studio quality.")
VOCES = {
    "hombre-energico": "Male, about 28 years old, bright mid-range voice. " + ESTILO,
    "hombre-epico": "Male, about 40 years old, deep warm voice, like an epic adventure trailer. " + ESTILO,
    "mujer-energica": "Female, about 27 years old, bright and expressive voice. " + ESTILO,
}
REFERENCIA = "¡No te lo pierdas! Son cinco mil soldados contra un puñado de valientes, y solo queda una salida. ¿Te atreverías a cruzar?"


def main(nombre):
    salida = Path("salida")
    salida.mkdir(exist_ok=True)
    torch.manual_seed(7)
    t = time.time()
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", device_map="cpu", dtype=torch.bfloat16)
    ref, hz = m.generate_voice_design(text=REFERENCIA, language="Spanish", instruct=VOCES[nombre])
    sf.write(salida / f"ref-{nombre}.wav", ref[0], hz)
    print(f"diseño: {len(ref[0]) / hz:.1f} s de audio en {time.time() - t:.0f} s", flush=True)
    del m
    gc.collect()
    ep = json.loads(Path("datos/episodios/rancagua-1814.json").read_text(encoding="utf-8"))
    textos = [e["texto_voz"] for e in ep["parte_1"]["escenas"]] + ep["parte_1"]["cierre_votacion"]
    t = time.time()
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-0.6B-Base", device_map="cpu", dtype=torch.float32)
    molde = m.create_voice_clone_prompt(ref_audio=(ref[0], hz), ref_text=REFERENCIA)
    print(f"carga: {time.time() - t:.0f} s", flush=True)
    t, trozos = time.time(), []
    for x in textos:
        s, hz = m.generate_voice_clone(text=x, language="Spanish", voice_clone_prompt=molde)
        print(f"{len(s[0]) / hz:5.1f} s  {x}", flush=True)
        trozos += [s[0], np.zeros(int(.12 * hz), "float32")]
    audio = np.concatenate(trozos)
    sf.write(salida / f"voz-{nombre}.wav", audio, hz)
    print(f"narración: {len(audio) / hz:.1f} s de audio en {time.time() - t:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1])
