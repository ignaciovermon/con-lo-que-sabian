import subprocess
from collections import Counter

import numpy as np
import pytest
from PIL import Image

from clqs import montaje


def test_parte_1_termina_con_las_cuatro_tarjetas_de_votacion(ep, ficha):
    t = montaje.tramos(ep, ficha, {"parte": "parte_1"})
    assert [x["visual"]["activa"] for x in t[-4:]] == ["AB", "A", "B", "AB"]
    assert t[0]["clave"] == "parte_1:1" and t[0]["voz"].startswith("Un oficial")
    assert len(t) == len(ep["parte_1"]["escenas"]) + 4


def test_parte_2_dice_el_porcentaje_en_palabras_y_lo_escribe_en_cifras(ep, ficha):
    t = montaje.tramos(ep, ficha, {"parte": "parte_2_alternativa", "apertura": "porcentaje", "pct": 64, "votos": {"A": 16, "B": 9}})
    assert t[0]["voz"] == "El sesenta y cuatro por ciento eligió despertar al telegrafista."
    assert t[0]["visual"]["pcts"] == {"A": 64, "B": 36}


@pytest.mark.parametrize("votos,frase", [({"A": 0, "B": 1}, "Con pocos votos,"), ({"A": 4, "B": 3}, "Con siete votos,")])
def test_pocos_votos(ep, ficha, votos, frase):
    t = montaje.tramos(ep, ficha, {"parte": "parte_2_real", "apertura": "pocos_votos", "pct": None, "votos": votos})
    assert t[0]["voz"].startswith(frase) and t[0]["visual"]["pcts"] is None


def test_solo_lo_imaginado_lleva_el_sello_hipotetico(ep, ficha):
    t = montaje.tramos(ep, ficha, {"parte": "parte_2_alternativa", "apertura": "porcentaje", "pct": 64, "votos": {"A": 16, "B": 9}})
    escenas = ep["parte_2_alternativa"]["escenas"]
    assert [x["hipotetica"] for x in t[2:]] == [e["hipotetica"] for e in escenas[1:]]
    assert t[1]["hipotetica"]  # la frase que declara el escenario
    assert all(":" not in x["sello"] for x in t if x["sello"])  # la hora de la parte 1 ya no vale


def test_los_planos_suman_exactamente_la_duracion_del_audio():
    tiempos, t = [], 0
    for d in [2.349, 3.017, 1.111, 3.999] * 5:
        tiempos.append((t, d - .28, d))
        t += d
    assert sum(montaje.fotogramas(tiempos)) == round(t * 30)


@pytest.mark.parametrize("tam", [(2000, 1300), (900, 1600), (3000, 700)])
def test_cualquier_foto_llena_el_cuadro_vertical(tam, tmp_path):
    Image.effect_noise(tam, 90).convert("RGB").save(tmp_path / "f.jpg")
    c = montaje.cuadro_foto(tmp_path / "f.jpg")
    assert c.size == (1620, 2880) and np.asarray(c).std() > 5


def test_foto_danada_no_detiene_el_video(tmp_path):
    (tmp_path / "f.jpg").write_bytes(b"no soy una foto")
    assert montaje.cuadro_foto(tmp_path / "f.jpg").size == (1620, 2880)


def test_render_completo_sin_red(ep, ficha, proyecto, monkeypatch):
    """Render real con FFmpeg, voz sintética de prueba y fotos generadas."""
    monkeypatch.setattr(montaje.voz, "decir", lambda t: (np.sin(np.arange(9600) / 20).astype("float32") * .3, 24000))
    monkeypatch.setattr(montaje.subtitulos, "escuchar", lambda w: [])
    Image.effect_noise((1200, 900), 80).convert("RGB").save(proyecto / "f.jpg")
    monkeypatch.setattr(montaje.imagenes, "descargar", lambda f: proyecto / "f.jpg")
    ep["parte_1"]["escenas"] = ep["parte_1"]["escenas"][:2]
    fotos = {"parte_1:1": {"url": "x"}}
    salida = proyecto / "v.mp4"
    dur = montaje.renderizar(ep, ficha, {"parte": "parte_1"}, fotos, salida)
    assert abs(dur - 6 * .68) < .1
    dato = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height", "-of", "csv=p=0", salida],
                          capture_output=True, text=True).stdout.split()
    assert dato == ["h264,1080,1920", "aac"]


def test_comprobar_rechaza_un_video_con_duracion_distinta(tmp_path):
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=1080x1920:d=1", "-f", "lavfi", "-t", "1", "-i", "sine",
                    tmp_path / "v.mp4"], check=True)
    with pytest.raises(montaje.VideoDefectuoso):
        montaje.comprobar(tmp_path / "v.mp4", 3.0)


def test_no_sale_un_video_sin_fotos(ep, ficha, proyecto, monkeypatch):
    def sin_red(f):
        raise RuntimeError("caído")
    monkeypatch.setattr(montaje.voz, "decir", lambda t: (np.ones(2400, "float32") * .1, 24000))
    monkeypatch.setattr(montaje.subtitulos, "escuchar", lambda w: [])
    monkeypatch.setattr(montaje.imagenes, "descargar", sin_red)
    with pytest.raises(montaje.VideoDefectuoso, match="fotos"):
        montaje.renderizar(ep, ficha, {"parte": "parte_1"}, {"parte_1:1": {"url": "x"}}, proyecto / "v.mp4")
