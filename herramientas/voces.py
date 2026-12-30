"""Diseña una voz nueva con Qwen3-TTS (Apache 2.0) y narra una muestra con ella. Uso: python -m herramientas.voces NOMBRE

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

from clqs import voz

ESTILO = (" Native Latin American Spanish speaker, soft neutral accent. He narrates an interactive suspense story in second person, close to the microphone, "
          "almost in a hushed tone, as if what he tells were happening right now to the listener. Slow and restrained, short sentences, long dramatic pauses, "
          "quiet tension that grows, pitch that falls at the end of each sentence. Intimate, warm, human and believable. "
          "Not an announcer, not an advertisement, not theatrical, not robotic, never shouting.")
VOCES = {  # las tres siguen el estilo del video de referencia de Ignacio, sin usar su audio: son voces inventadas
    "suspenso-intimo": "Man, 33 years old, natural medium-low voice, soft and slightly breathy." + ESTILO,
    "suspenso-calido": "Man, 40 years old, warm low voice, a little husky, calm." + ESTILO,
    "suspenso-cercano": "Man, 28 years old, clear natural voice, medium pitch, calm and attentive." + ESTILO,
}
TONO = {n: (100, 150) for n in VOCES}  # Hz; fuera del rango suena a grito o a otra edad
REFERENCIA = ("Es de noche. Estás solo... y alguien golpea la puerta. No abras todavía. Escucha. Quedan tres minutos para decidir. "
              "Si te equivocas, nadie va a venir a buscarte. ¿Qué haces?")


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


def calidad(a, hz):
    """Naturalidad estimada por NISQA, de 1 a 5. Orienta la elección; la última palabra es del oído."""
    from torchmetrics.functional.audio.nisqa import non_intrusive_speech_quality_assessment as nisqa
    return float(nisqa(torch.from_numpy(np.ascontiguousarray(a, "float32")), hz)[0])


def variacion(a, hz):
    """Cuánto sube y baja el tono, en semitonos: una voz plana suena a robot."""
    v = [f for i in range(0, len(a) - hz // 2, hz // 2) if (f := tono(a[i:i + hz // 2], hz))]
    return float(np.std(12 * np.log2(np.array(v) / np.median(v)))) if len(v) > 3 else 0


def disenar(nombre):
    """Cuatro intentos: se queda con el más natural entre los que tienen un tono grave de hombre."""
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", device_map="cpu", dtype=torch.bfloat16)
    abajo, arriba = TONO.get(nombre, (80, 150))
    mejor = None
    for semilla in range(1, 5):
        torch.manual_seed(semilla)
        t = time.time()
        a, hz = m.generate_voice_design(text=REFERENCIA, language="Spanish", instruct=VOCES[nombre])
        f, q = tono(a[0], hz), calidad(a[0], hz)
        print(f"diseño {semilla}: {f:.0f} Hz, calidad {q:.2f}, {len(a[0]) / hz:.1f} s de audio en {time.time() - t:.0f} s", flush=True)
        nota = q - max(0, abajo - f, f - arriba) / 10
        if mejor is None or nota > mejor[0]:
            mejor = (nota, a[0], hz)
    return mejor[1:]


def oir(ruta):
    from faster_whisper import WhisperModel
    a, hz = sf.read(ruta, dtype="float32")
    a = np.interp(np.arange(0, len(a) / hz, 1 / 16000), np.arange(len(a)) / hz, a).astype("float32")
    partes, _ = WhisperModel("small", device="cpu", compute_type="int8").transcribe(a, language="es")
    return " ".join(p.text.strip() for p in partes)


def main(nombre):
    """La muestra pasa por el mismo código que narra los videos. Con «actual» mide la voz que ya se usa."""
    salida, marca = Path("salida"), Path("marca")
    salida.mkdir(exist_ok=True)
    if nombre != "actual":
        ref, hz = disenar(nombre)
        sf.write(salida / f"ref-{nombre}.wav", ref, hz)
        sf.write(marca / "voz.wav", ref, hz)
        (marca / "voz.txt").write_text(REFERENCIA, encoding="utf-8")
        gc.collect()
    ep = json.loads(Path("datos/episodios/rancagua-1814.json").read_text(encoding="utf-8"))
    textos = [e["texto_voz"] for e in ep["parte_1"]["escenas"]] + ep["parte_1"]["cierre_votacion"]
    t = time.time()
    audio, hz, _ = voz._unir([voz._con_molde(x) for x in textos], voz.PAUSA_MOLDE)
    sf.write(salida / f"voz-{nombre}.wav", audio, hz)
    print(f"RESULTADO {nombre}: {len(audio) / hz:.1f} s de audio en {time.time() - t:.0f} s, {tono(audio, hz):.0f} Hz, "
          f"variación {variacion(audio, hz):.1f}, calidad {calidad(audio, hz):.2f}")
    print("se entiende:", oir(salida / f"voz-{nombre}.wav"))


if __name__ == "__main__":
    main(sys.argv[1])
