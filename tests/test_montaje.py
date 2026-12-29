import subprocess

import numpy as np
import pytest

from clqs import animacion, montaje, sonido

VOTO_B = {"parte": "parte_2_alternativa", "apertura": "porcentaje", "pct": 64, "votos": {"A": 9, "B": 16}}


def test_parte_1_termina_con_las_cuatro_frases_de_votacion(ep, ficha):
    t = montaje.tramos(ep, ficha, {"parte": "parte_1"})
    assert [x["visual"]["activa"] for x in t[-4:]] == ["AB", "A", "B", "AB"]
    assert t[0]["clave"] == "parte_1:1" and t[0]["voz"].startswith("Veintidós hombres")
    assert t[0]["visual"]["dibujo"] == ep["parte_1"]["escenas"][0]["dibujo"]
    assert len(t) == len(ep["parte_1"]["escenas"]) + 4


def test_parte_2_dice_el_porcentaje_en_palabras_y_lo_escribe_en_cifras(ep, ficha):
    t = montaje.tramos(ep, ficha, VOTO_B)
    assert t[0]["voz"] == "El sesenta y cuatro por ciento eligió esperar un barco mejor."
    assert t[0]["visual"]["pcts"] == {"B": 64, "A": 36}


def test_sin_votos_lo_dice(ep, ficha):
    t = montaje.tramos(ep, ficha, {"parte": "parte_2_real", "apertura": "pocos_votos", "pct": None, "votos": {"A": 0, "B": 0}})
    assert t[0]["voz"] == "Sin votos, esto fue lo que hizo Pardo." and t[0]["visual"]["pcts"] is None


def test_con_pocos_votos_nombra_al_ganador_sin_porcentaje(ep, ficha):
    t = montaje.tramos(ep, ficha, {"parte": "parte_2_alternativa", "apertura": "mayoria", "pct": None, "votos": {"A": 1, "B": 2}})
    assert t[0]["voz"] == "La votación eligió esperar un barco mejor."
    v = t[0]["visual"]
    assert (v["titulo"], v["activa"], v["pcts"]) == ("ASÍ VOTARON", "B", None)


def test_solo_lo_imaginado_lleva_el_sello_hipotetico(ep, ficha):
    t = montaje.tramos(ep, ficha, VOTO_B)
    escenas = ep["parte_2_alternativa"]["escenas"]
    assert [x["hipotetica"] for x in t[2:]] == [e["hipotetica"] for e in escenas[1:]] and t[1]["hipotetica"]
    assert all((x["sello"] == "ESCENARIO HIPOTÉTICO") == x["hipotetica"] for x in t[1:])


def test_en_un_escenario_de_futuro_las_dos_ramas_van_rotuladas(ep, ficha):
    f = {**ficha, "tipo": "futuro"}
    real = montaje.tramos(ep, f, {"parte": "parte_2_real", "apertura": "pocos_votos", "pct": None, "votos": {"A": 4, "B": 3}})
    assert all(x["sello"] == "ESCENARIO FUTURO" for x in real[1:]) and all(x["sello"] == "ESCENARIO FUTURO" for x in montaje.tramos(ep, f, VOTO_B)[1:])
    assert "PASÓ" not in real[0]["visual"]["titulo"]
    assert "pasó" not in " ".join(x["voz"] for x in montaje.tramos_largos(ep, f, VOTO_B, 1) if x["clave"] is None)


def test_los_planos_suman_exactamente_la_duracion_del_audio():
    tiempos, t = [], 0
    for d in [2.349, 3.017, 1.111, 3.999] * 5:
        tiempos.append((t, d - .28, d))
        t += d
    assert sum(montaje.fotogramas(tiempos)) == round(t * 30)


def test_armar_junta_la_votacion_en_un_solo_plano(ep, ficha):
    partes = montaje.tramos(ep, ficha, {"parte": "parte_1"})
    tiempos = [(3. * i, 2.7, 3.) for i in range(len(partes))]
    v = montaje.armar(partes, tiempos, [], ficha, animacion.VERTICAL)
    n = len(ep["parte_1"]["escenas"])
    assert len(v.planos) == n + 1 and v.planos[-1]["marcas"] == [3. * (n + k) for k in range(4)]
    assert v.planos[0]["titulo"] == ("LA YELCHO", "PARTE 1") and v.planos[1]["titulo"] is None
    assert v.planos[-1]["fin"] == 3. * len(partes)
    assert "PARDO" in v.nombres and v.grupos[0][0][0] == "22"


def test_el_sonido_dura_lo_justo_y_baja_con_la_voz():
    voz = np.zeros(48000 * 6, "float32")
    voz[:48000 * 3] = np.sin(np.arange(48000 * 3) / 30) * .5
    m = sonido.mezclar(voz, 48000, 6.0, cortes=[3.], golpes=[1.], viento=[(0, 6, 1.)], semilla="x")
    assert len(m) == 48000 * 6 and np.abs(m).max() <= 1
    assert np.abs(m[48000 * 4:]).mean() > .005
    assert not np.array_equal(m, sonido.mezclar(voz, 48000, 6.0, [3.], [1.], [(0, 6, 1.)], "otra historia"))


@pytest.fixture
def voz_corta(monkeypatch):
    monkeypatch.setattr(montaje.voz, "decir", lambda t: (np.sin(np.arange(4800) / 20).astype("float32") * .3, 24000))
    monkeypatch.setattr(montaje.subtitulos, "escuchar", lambda w: [])


def test_render_completo(ep, ficha, proyecto, voz_corta):
    """Render real: dibujos, sonido y FFmpeg, con una voz de prueba."""
    ep["parte_1"]["escenas"] = ep["parte_1"]["escenas"][:2]
    salida = proyecto / "v.mp4"
    dur = montaje.renderizar(ep, ficha, {"parte": "parte_1"}, salida)
    assert abs(dur - 6 * .48) < .1
    dato = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height", "-of", "csv=p=0", salida],
                          capture_output=True, text=True).stdout.split()
    assert dato == ["h264,1080,1920", "aac"]


def test_comprobar_rechaza_un_video_con_duracion_distinta(tmp_path):
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=1080x1920:d=1", "-f", "lavfi", "-t", "1", "-i", "sine",
                    tmp_path / "v.mp4"], check=True)
    with pytest.raises(montaje.VideoDefectuoso):
        montaje.comprobar(tmp_path / "v.mp4", 3.0)


def test_la_fecha_solo_acompana_al_comienzo_y_la_vuelta_a_lo_real_se_anuncia(ep, ficha):
    uno = [x["sello"] for x in montaje.tramos(ep, ficha, {"parte": "parte_1"})]
    assert uno[1] == uno[2] == ficha["sello"] and not any(uno[3:])
    assert montaje.tramos(ep, ficha, VOTO_B)[-1]["sello"] == "LO QUE PASÓ DE VERDAD"
