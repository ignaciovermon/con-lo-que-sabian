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

ESTILO = (" Native Latin American Spanish speaker, soft neutral accent. He tells an interactive suspense story in second person, close to the microphone, "
          "as if it were happening right now to the listener. Very expressive and wide intonation: the pitch rises with intrigue on key words and questions, "
          "then drops on the revelation. Unhurried, short sentences, dramatic pauses, tension that grows. Human, warm and believable, bright and clear tone. "
          "Not deep, not monotone, not an announcer, not an advertisement, not robotic, never shouting.")
VOCES = {  # las tres siguen el estilo del video de referencia de Ignacio, sin usar su audio: son voces inventadas
    "intriga-joven": "Man, 26 years old, tenor, medium-high pitch, lively and intrigued." + ESTILO,
    "intriga-narrador": "Man, 32 years old, clear baritenor voice, medium pitch, captivating storyteller." + ESTILO,
    "intriga-amigo": "Man, 30 years old, light natural voice, medium pitch, like a friend telling you a secret he can barely keep." + ESTILO,
}
TONO = {n: (115, 155) for n in VOCES}  # Hz; el narrador de referencia mide 135
REFERENCIA = ("Es de noche. Estás solo... y alguien golpea la puerta. No abras todavía. Escucha. Quedan tres minutos para decidir. "
              "Si te equivocas, nadie va a venir a buscarte. ¿Qué haces?")


def tonos(a, hz):
    """Altura de la voz en cada instante, en Hz, solo donde se mantiene firme."""
    n, r = int(.05 * hz), []
    v, abajo, arriba = np.hanning(n), int(hz / 350), int(hz / 65)
    peso = np.fft.irfft(abs(np.fft.rfft(v, 2 * n)) ** 2)[:n // 2]
    for i in range(0, len(a) - n, n // 5):
        x = a[i:i + n] * v
        if (x ** 2).mean() < 1e-4:
            r.append(0)
            continue
        c = np.fft.irfft(abs(np.fft.rfft(x, 2 * n)) ** 2)[:n // 2] / peso
        k = abajo + c[abajo:arriba].argmax()
        # el primer pico casi igual de alto: así no se confunde con la octava de abajo
        k = next((j for j in range(abajo + 1, k) if c[j] > .9 * c[k] and c[j - 1] <= c[j] >= c[j + 1]), k)
        r.append(hz / k if c[k] > .6 * c[0] else 0)
    return np.array([r[i] for i in range(1, len(r) - 1) if min(r[i - 1:i + 2]) > 0 and max(r[i - 1:i + 2]) < 1.12 * min(r[i - 1:i + 2])] or [1.0])


def tono(a, hz):
    return float(np.median(tonos(a, hz)))


def calidad(a, hz):
    """Naturalidad estimada por NISQA, de 1 a 5. Orienta la elección; la última palabra es del oído."""
    from torchmetrics.functional.audio.nisqa import non_intrusive_speech_quality_assessment as nisqa
    return float(nisqa(torch.from_numpy(np.ascontiguousarray(a, "float32")), hz)[0])


def variacion(a, hz):
    """Recorrido del tono, en semitonos: una voz plana suena a robot. El narrador de referencia recorre 11."""
    bajo, alto = np.percentile(tonos(a, hz), [10, 90])
    return float(12 * np.log2(alto / bajo))


def disenar(nombre):
    """Cinco intentos: se queda con el más natural y expresivo entre los que tienen el tono buscado."""
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", device_map="cpu", dtype=torch.bfloat16)
    abajo, arriba = TONO.get(nombre, (80, 150))
    mejor = None
    for semilla in range(1, 6):
        torch.manual_seed(semilla)
        t = time.time()
        a, hz = m.generate_voice_design(text=REFERENCIA, language="Spanish", instruct=VOCES[nombre])
        f, q, v = tono(a[0], hz), calidad(a[0], hz), variacion(a[0], hz)
        print(f"diseño {semilla}: {f:.0f} Hz, recorrido {v:.1f}, calidad {q:.2f}, {len(a[0]) / hz:.1f} s de audio en {time.time() - t:.0f} s", flush=True)
        nota = q + min(v, 11) / 5 - max(0, abajo - f, f - arriba) / 10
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
