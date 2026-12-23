from clqs.subtitulos import agrupar, alinear, ass, tiempos


def test_las_palabras_reconocidas_conservan_su_tiempo():
    oidas = [("Un", 0.0, 0.2), ("oficial", 0.2, 0.7), ("mira", 0.7, 1.0)]
    assert alinear(oidas, ["Un", "oficial", "mira"], 0, 1.0) == [(0.0, 0.2), (0.2, 0.7), (0.7, 1.0)]


def test_una_cifra_ocupa_el_tiempo_de_sus_palabras_habladas():
    oidas = [("Es", 0, .2), ("el", .2, .3), ("quince", .3, .7), ("de", .7, .8), ("abril", .8, 1.2)]
    r = alinear(oidas, ["Es", "el", "15", "de", "abril"], 0, 1.2)
    assert r[2] == (.3, .7)


def test_varias_palabras_se_reparten_el_hueco_de_una_mal_oida():
    oidas = [("hola", 0, .5), ("xx", .5, 1.5), ("fin", 1.5, 2)]
    r = alinear(oidas, ["hola", "uno", "dos", "fin"], 0, 2)
    assert r[1] == (.5, 1.0) and r[2] == (1.0, 1.5)


def test_sin_reconocimiento_reparte_por_largo_y_llena_la_frase():
    r = alinear([], ["a", "bastante", "fin."], 2.0, 5.0)
    assert r[0][0] == 2.0 and r[-1][1] == 5.0
    assert r[1][1] - r[1][0] > r[0][1] - r[0][0]


def test_los_tiempos_nunca_retroceden_ni_salen_de_la_escena():
    oidas = [("tres", 1.5, 1.2), ("dos", .1, 9)]
    r = alinear(oidas, ["uno", "dos", "tres", "cuatro"], 0, 2)
    planos = [x for par in r for x in par]
    assert planos == sorted(planos) and planos[-1] <= 2


def test_escena_mal_reconocida_usa_la_estimacion():
    # Whisper oyó otra cosa: no hay que fiarse de sus marcas
    r = tiempos([("ruido", 1.9, 2.0)], "Una frase normal aquí", "Una frase normal aquí", 0, 2)
    assert r[0][0] == 0 and r[0][1] < 1


def test_grupos_de_hasta_cuatro_palabras_y_corte_en_puntuacion():
    g = agrupar("Es el 15 de abril de 1912. Su barco".split())
    assert max(map(len, g)) <= 4
    assert [6] in [x[-1:] for x in g]
    assert sum(g, []) == list(range(9))


def test_ass_resalta_la_palabra_activa_y_marca_lo_hipotetico():
    t = ass([("Hola mundo", [(0, .5), (.5, 1)])], [("ESCENARIO HIPOTÉTICO", 0, 1, True)])
    assert t.count(",Sub,") == 2
    assert "&H003BA9F2&}mundo" in t
    assert "SelloHip,{\\pos(104,284)}ESCENARIO HIPOTÉTICO" in t


def test_ass_no_deja_que_el_texto_inyecte_ordenes():
    assert "{\\b1}" not in ass([("{\\b1}hola", [(0, 1)])], [])


def test_el_reconocimiento_recibe_audio_a_16_khz(tmp_path, monkeypatch):
    """Se le pasa el audio ya leído: el lector propio de faster-whisper falla con versiones nuevas de PyAV."""
    import numpy as np
    import soundfile as sf
    from types import SimpleNamespace as N
    from clqs import subtitulos
    sf.write(tmp_path / "v.wav", np.zeros(48000, "float32"), 24000)
    recibido = []

    def transcribir(audio, **k):
        recibido.append(audio)
        return [N(words=[N(word=" hola", start=0.1, end=0.4)])], None
    monkeypatch.setattr(subtitulos, "_whisper", lambda: N(transcribe=transcribir))
    assert subtitulos.escuchar(tmp_path / "v.wav") == [("hola", 0.1, 0.4)]
    assert recibido[0].dtype == np.float32 and len(recibido[0]) == 32000
