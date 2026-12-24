"""Banda sonora generada: música suave, viento según el clima, soplidos en los cortes y golpecitos en los rótulos."""
import random
import subprocess

import numpy as np

from . import datos

HZ = 48000
PROGRESIONES = (  # acordes menores y mayores, en semitonos desde la nota base
    ((0, 3, 7), (-2, 2, 5), (-4, 0, 3), (-5, -1, 2)), ((0, 3, 7), (-4, 0, 3), (3, 7, 10), (-2, 2, 5)),
    ((0, 3, 7), (5, 8, 12), (-4, 0, 3), (-5, -1, 2)), ((0, 3, 7), (0, 3, 8), (-2, 2, 5), (-5, 0, 2)))


def _pista(n, azar):
    """Una pista de musica/, si hay, en bucle. Si no, acordes con un pulso grave, distintos en cada historia."""
    pistas = sorted(p for p in (datos.RAIZ / "musica").glob("*") if p.suffix.lower() in (".mp3", ".ogg", ".wav", ".m4a", ".flac"))
    if pistas:
        crudo = subprocess.run(["ffmpeg", "-v", "error", "-i", str(azar.choice(pistas)), "-f", "f32le", "-ac", "1", "-ar", str(HZ), "-"],
                               capture_output=True, check=True).stdout
        m = np.resize(np.frombuffer(crudo, "float32"), n).astype(float)
        return m * .06 / max(1e-6, np.sqrt((m ** 2).mean()))
    base, paso, acordes, m = 110 * 2 ** (azar.randint(-3, 3) / 12), azar.uniform(2.9, 3.6), azar.choice(PROGRESIONES), np.zeros(n)
    for j in range(int(n / HZ / paso) + 1):
        a = int(j * paso * HZ)
        s = np.arange(min(n - a, int((paso + .4) * HZ))) / HZ
        nivel = np.minimum(1, s / .5) * np.clip((paso + .4 - s) / .5, 0, 1)
        for nota in acordes[j % 4]:
            f = base * 2 ** (nota / 12)
            m[a:a + len(s)] += nivel * (np.sin(2 * np.pi * f * s) + .35 * np.sin(4 * np.pi * f * s) + .4 * np.sin(np.pi * f * s))
    m *= .13 / max(1e-6, np.abs(m).max())
    s = np.arange(9000) / HZ
    golpe = .13 * np.sin(2 * np.pi * (52 * s + 2 * (1 - np.exp(-s * 30)))) * np.exp(-s * 22)
    for j in range(int(n / HZ / (paso / 4))):
        _poner(m, j * paso / 4, golpe)
    return m


def _poner(m, t, s):
    a = max(0, int(t * HZ))
    s = s[:max(0, len(m) - a)]
    m[a:a + len(s)] += s


def _viento(n, tramos, azar):
    """Ruido filtrado que sube y baja. tramos: [(ini, fin, fuerza)]."""
    r = np.fft.rfft(azar.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / HZ)
    ruido = np.fft.irfft(r * np.exp(-np.log(np.maximum(f, 1) / 420) ** 2 / .5), n)
    t = np.arange(n) / HZ
    puntos, niveles = [0.], [0.]
    for a, b, fuerza in tramos:
        puntos += [a + .15, max(a + .16, b - .15)]
        niveles += [fuerza, fuerza]
    return ruido / np.abs(ruido).max() * (.5 + .5 * np.sin(t * .7) * np.sin(t * .31 + 1)) * np.interp(t, puntos, niveles) * .2


def mezclar(voz, hz, total, cortes, golpes, viento, semilla):
    """Voz con su fondo, que baja mientras se habla. Mono a 48 kHz, entre -1 y 1."""
    n = round(total * HZ)
    voz = np.interp(np.arange(n) / HZ, np.arange(len(voz)) / hz, voz, right=0)
    azar = random.Random(semilla)
    ruido = np.random.default_rng(azar.randrange(2 ** 32))
    fondo = _pista(n, azar) + _viento(n, viento, ruido)
    s = np.arange(HZ // 4) / HZ
    for t in cortes:
        _poner(fondo, t - .08, np.diff(ruido.standard_normal(len(s) + 1)) * np.sin(np.pi * s / .25) ** 2 * .045)
    toque = np.sin(2 * np.pi * (380 * s + 900 * s * s)) * np.exp(-s * 26) * .3
    for t in golpes:
        _poner(fondo, t, toque)
    bloque = 480
    nivel = np.convolve(np.abs(voz)[::bloque], np.ones(20) / 20, "same")
    fondo *= np.interp(np.arange(n), np.arange(len(nivel)) * bloque, 1 - .45 * np.minimum(1, nivel / .05))
    m = voz * .9 / max(1e-6, np.abs(voz).max()) + fondo
    return (m / max(1., np.abs(m).max())).astype("float32")
