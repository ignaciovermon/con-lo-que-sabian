import subprocess
from types import SimpleNamespace as N

import numpy as np
import pytest
from PIL import Image

from clqs import datos, flujo, montaje
from test_flujo import ID, s  # noqa: F401

VOTOS = {"parte": "parte_2_alternativa", "apertura": "porcentaje", "pct": 64, "votos": {"A": 16, "B": 9}}


def test_el_video_largo_trae_lo_real_y_tambien_la_rama_imaginada(ep, ficha):
    t = montaje.tramos_largos(ep, ficha, VOTOS, 3)
    claves = [x["clave"] for x in t if x["clave"]]
    assert t[0]["visual"] == {"tipo": "portada", "numero": 3}
    partes = list(dict.fromkeys(c.split(":")[0] for c in claves))
    assert partes == ["parte_1", "parte_2_real", "parte_2_alternativa"]
    voces = [x["voz"] for x in t]
    assert ep["parte_1"]["cierre_votacion"][3] not in voces  # la votación ya terminó
    assert "El sesenta y cuatro por ciento eligió despertar al telegrafista." in voces


def test_render_horizontal(ep, ficha, proyecto, monkeypatch):
    monkeypatch.setattr(montaje.voz, "decir", lambda t: (np.ones(4800, "float32") * .1, 24000))
    monkeypatch.setattr(montaje.subtitulos, "escuchar", lambda w: [])
    Image.effect_noise((700, 1000), 80).convert("RGB").save(proyecto / "f.jpg")
    monkeypatch.setattr(montaje.imagenes, "descargar", lambda f: proyecto / "f.jpg")
    for p in ("parte_1", "parte_2_real", "parte_2_alternativa"):
        ep[p]["escenas"] = ep[p]["escenas"][:1]
    videos = []
    for n in (1, 2):
        videos.append(proyecto / f"{n}.mp4")
        montaje.renderizar_largo(ep, ficha, VOTOS, {"parte_1:1": {"url": "x"}}, videos[-1], n)
    total = montaje.unir(videos, proyecto / "largo.mp4")
    uno = montaje.duracion(videos[0])
    assert abs(total - 2 * uno) < .2
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "csv=p=0",
                        proyecto / "largo.mp4"], capture_output=True, text=True).stdout.strip()
    assert r == "1920,1080"


def test_capitulos():
    t = flujo.capitulos([("Uno", 130.4), ("Dos", 3500), ("Tres", 60)])
    assert t.split("\n") == ["0:00 Uno", "2:10 Dos", "1:00:30 Tres"]


@pytest.fixture
def cuatro(s, ep, monkeypatch):  # noqa: F811
    estado = {"telegram_offset": 0, "episodios": {}}
    for id_ in list(datos.fichas())[:4]:
        datos.guardar(f"datos/episodios/{id_}.json", {**ep, "id": id_})
        estado["episodios"][id_] = {"estado": "terminado", "version": 1, "piezas": [
            {"parte": "parte_1", "fecha": datos.ahora(), "ids": {}, "telegram": True}, {**VOTOS, "fecha": datos.ahora(), "ids": {}, "telegram": True}]}
    datos.guardar_estado(estado)
    s.subidas = []
    s.redes["youtube"].subir = lambda *a, **k: s.subidas.append((a, k)) or "largo1"
    s.renderizar_largo = lambda *a: 120.0
    s.unir = lambda videos, salida: 480.0
    return s


def test_compilar_sube_en_privado_y_no_repite_sagas(cuatro):
    flujo.compilar(cuatro)
    (video, titulo, descripcion, _), k = cuatro.subidas[0]
    assert k == {"privacidad": "private"} and "0:00" in descripcion and "6:00" in descripcion and len(titulo) <= 100
    assert "studio.youtube.com/video/largo1" in cuatro.bot.textos[-1]
    flujo.compilar(cuatro)
    assert len(cuatro.subidas) == 1 and "faltan" in cuatro.bot.textos[-1].lower()


def test_semanal_avisa_cuando_hay_sagas_para_compilar(cuatro):
    flujo.semanal(cuatro)
    assert "Compilar" in cuatro.bot.textos[-1]


def test_semanal_da_la_mediana(s):  # noqa: F811
    datos.guardar_estado({"telegram_offset": 0, "episodios": {f"e{i}": {"estado": "terminado", "piezas": [
        {"parte": "parte_1", "fecha": datos.ahora(), "ids": {"youtube": f"v{i}"}, "duracion": 40}]} for i in range(3)}})
    s.redes = {"youtube": N(metricas=lambda ids, a, b: {v: {"vistas": 100, "segundos": 20 + 5 * n, "porcentaje": 50 + 10 * n, "seguidores": n}
                                                      for n, v in enumerate(ids)})}
    flujo.semanal(s)
    assert "Mediana: 25 s, 60 % visto, 1 seguidores" in s.bot.textos[-1]
