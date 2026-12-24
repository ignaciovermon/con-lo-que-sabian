"""La puesta en escena: quién va dónde y qué se ve en cada momento."""
import copy

import numpy as np
import pytest

from clqs import animacion, datos, personajes
from clqs.dibujo import lienzo, pixeles
from clqs.objetos import OBJETOS

ACTIVAS = [f for f in datos.fichas().values() if f["estado"] == "pendiente_revision_humana"]


def escena(lugar="puerto", pers=(), objetos=(), **k):
    return {"lugar": lugar, "personajes": [{"quien": q, "gesto": "quieto", "cara": "serio"} for q in pers], "objetos": list(objetos),
            "clima": "despejado", "tono": "neutro", "camara": "quieta", **k}


def imagen(video, t):
    s = lienzo(video.w, video.h)
    animacion.cuadro(s.getCanvas(), video, t)
    return pixeles(s)[..., :3].astype(int)


def video(ficha, *planos, fmt=animacion.VERTICAL, palabras=()):
    planos = [{"ini": 3. * i, "fin": 3. * (i + 1), "sello": "", "hipotetica": False, "titulo": None, **p} for i, p in enumerate(planos)]
    return animacion.Video(fmt.w, fmt.h, ficha["dibujo"], (ficha["opcion_a"], ficha["opcion_b"]), planos, animacion.grupos(palabras), frozenset({"PARDO"}))


@pytest.mark.parametrize("pers,objs", [
    (["pardo"], []), (["pardo"], ["vapor"]), (["pardo", "jefe"], []), (["pardo", "jefe", "shackleton"], ["bandera_chile"]),
    (["naufragos"], ["botes_refugio"]), (["naufragos", "pardo"], []), (["naufragos", "pardo", "jefe"], []), ([], ["vapor", "tempano"])])
@pytest.mark.parametrize("ancho", [False, True])
def test_nadie_queda_fuera_del_cuadro_ni_encima_de_otro(ficha, pers, objs, ancho):
    figuras, cosas = animacion.colocar(escena(pers=pers, objetos=objs), ficha["dibujo"], ancho)
    margen = 700 if ancho else 0
    esperadas = sum(ficha["dibujo"]["elenco"][q].get("grupo", 1) for q in pers)
    assert len(figuras) == esperadas and len(cosas) == len(objs)
    for f in figuras:
        assert 80 - margen <= f.x <= 1000 + margen and 1400 < f.y <= 1900
    for a in figuras:
        for b in figuras:
            assert a is b or abs(a.x - b.x) > 60 or abs(a.y - b.y) > 60
    for c in cosas:
        medio = OBJETOS[c.nombre].ancho * c.escala / 2
        assert c.x - medio > -120 - margen and c.x + medio < 1200 + margen


def test_dos_barcos_no_se_tapan(ficha):
    _, (a, b) = animacion.colocar(escena("mar", objetos=["vapor", "tempano"]), ficha["dibujo"], False)
    assert a.x + OBJETOS[a.nombre].ancho * a.escala / 2 <= b.x - OBJETOS[b.nombre].ancho * b.escala / 2 + 40


def test_con_dos_personas_se_miran(ficha):
    (a, b), _ = animacion.colocar(escena(pers=["pardo", "jefe"]), ficha["dibujo"], False)
    assert a.x < b.x and a.mira > 0 > b.mira


@pytest.mark.parametrize("f", ACTIVAS, ids=lambda f: f["id"])
@pytest.mark.parametrize("fmt", [animacion.VERTICAL, animacion.HORIZONTAL], ids=["vertical", "horizontal"])
def test_la_portada_y_la_votacion_de_cada_ficha_se_pintan(f, fmt):
    v = video(f, {"tipo": "tarjeta", "pregunta": True, "titulo_tarjeta": "¿QUÉ HABRÍAS HECHO TÚ?", "pcts": None, "activa": "AB", "pie": "x", "marcas": [0, .5, 1, 1.5]},
              {"tipo": "tarjeta", "pregunta": False, "titulo_tarjeta": "ASÍ VOTARON", "pcts": {"A": 64, "B": 36}, "activa": "A", "pie": "x", "marcas": [3.]}, fmt=fmt)
    assert imagen(v, 2.2).std() > 25 and np.abs(imagen(v, 2.2) - imagen(v, 5.)).mean() > 3


@pytest.mark.parametrize("cambio", [{"clima": "nieve"}, {"tono": "tension"}, {"cartel": "22 VIVOS"},
                                    {"iconos": [{"objeto": "radio", "tachado": True}]}, {"iconos": [{"objeto": "radio", "tachado": False}]}])
def test_cada_detalle_de_la_escena_se_ve(ficha, cambio):
    base = escena(pers=["pardo"])
    a, b = (imagen(video(ficha, {"tipo": "escena", "dibujo": d}), 2) for d in (base, {**base, **cambio}))
    assert np.abs(a - b).mean() > .1


def test_un_icono_tachado_no_es_igual_a_uno_sin_tachar(ficha):
    a, b = (imagen(video(ficha, {"tipo": "escena", "dibujo": escena(pers=["pardo"], iconos=[{"objeto": "radio", "tachado": x}])}), 2) for x in (True, False))
    assert np.abs(a - b).mean() > .2


@pytest.mark.parametrize("camara", ["acercar", "alejar", "izquierda", "derecha"])
def test_la_camara_se_mueve(ficha, camara):
    v = video(ficha, {"tipo": "escena", "dibujo": escena("oficina", camara=camara, pers=["pardo"])})
    assert np.abs(imagen(v, .3) - imagen(v, 2.8)).mean() > 4


def test_el_mapa_muestra_la_ruta(ficha):
    d = escena("mapa", ruta=["Punta Arenas", "Isla Elefante"])
    v = video(ficha, {"tipo": "escena", "dibujo": d})
    assert np.abs(imagen(v, .1) - imagen(v, 2.9)).mean() > 1


def test_lo_imaginado_lleva_rotulo_y_lo_real_no(ficha):
    base = {"tipo": "escena", "dibujo": escena(pers=["pardo"])}
    a, b = (imagen(video(ficha, {**base, "sello": s, "hipotetica": bool(s)}), 1.5)[180:330] for s in ("", "ESCENARIO HIPOTÉTICO"))
    assert np.abs(a - b).mean() > 15


def test_los_subtitulos_salen_por_grupos_cortos_y_en_su_momento(ficha):
    palabras = [[("Luis", 0, .3), ("Pardo", .3, .8), ("decide", .8, 1.2), ("zarpar", 1.2, 1.6), ("solo.", 1.6, 2)], [("Fin.", 3, 3.5)]]
    g = animacion.grupos(palabras)
    assert all(len(" ".join(p for p, *_ in x)) <= 17 for x in g) and [p for x in g for p, *_ in x][0] == "LUIS"
    v = video(ficha, {"tipo": "escena", "dibujo": escena()}, {"tipo": "escena", "dibujo": escena()}, palabras=palabras)
    sin = v._replace(grupos=[])
    assert np.abs(imagen(v, 1) - imagen(sin, 1))[1200:1380].mean() > 8
    assert np.abs(imagen(v, 2.7) - imagen(sin, 2.7)).max() == 0


def test_un_texto_largo_se_achica_hasta_caber():
    tam, lineas = animacion.ajustar("UNA OPCIÓN LARGUÍSIMA QUE NO TERMINA NUNCA DE EXPLICARSE", 70, 500, 3)
    assert len(lineas) <= 3 and tam < 70


def test_la_hoja_de_revision_trae_todas_las_escenas(ep, ficha, tmp_path):
    ruta = animacion.hoja(ep, ficha, tmp_path / "h.jpg")
    import skia
    img = skia.Image.open(str(ruta))
    total = sum(len(ep[p]["escenas"]) for p in ("parte_1", "parte_2_real", "parte_2_alternativa"))
    assert img.height() // 600 == -(-total // 5)


def test_el_elenco_de_las_fichas_se_puede_vestir():
    for f in ACTIVAS:
        for p in f["dibujo"]["elenco"].values():
            assert personajes.grupo(p) if "grupo" in p else personajes.crear(p)


def test_pintar_no_cambia_el_guion(ficha):
    v = video(ficha, {"tipo": "escena", "dibujo": escena(pers=["pardo"])})
    antes = copy.deepcopy(v)
    imagen(v, 1)
    assert v == antes


def test_en_el_video_largo_la_pregunta_va_sin_la_despedida(ficha):
    v = video(ficha, {"tipo": "tarjeta", "pregunta": True, "titulo_tarjeta": "¿QUÉ?", "pcts": None, "activa": "AB", "pie": "x", "marcas": [0, .5, 1]},
              fmt=animacion.HORIZONTAL)
    assert imagen(v, 2.5).std() > 20


def test_las_lineas_de_una_opcion_quedan_parejas():
    assert animacion.ajustar("ZARPAR CON LA YELCHO", 66, 590, 2)[1] == ["ZARPAR CON", "LA YELCHO"]


def test_las_tarjetas_no_tapan_la_cara_del_protagonista(ficha):
    con = {"tipo": "tarjeta", "pregunta": True, "titulo_tarjeta": "¿QUÉ?", "pcts": None, "activa": "AB", "pie": "x", "marcas": [0, .5, 1, 1.5]}
    sin_gente = {**ficha, "dibujo": {**ficha["dibujo"], "portada": {**ficha["dibujo"]["portada"], "personajes": []}}}
    dif = np.abs(imagen(video(ficha, con), 2.5) - imagen(video(sin_gente, con), 2.5)).sum(-1) > 30
    filas = np.nonzero(dif.sum(1) > 60)[0]
    assert 985 < filas.min() < 1150


def test_el_barco_puede_ir_sin_nombre(ficha):
    a, b = (imagen(video(ficha, {"tipo": "escena", "dibujo": escena("mar", objetos=["vapor"], **k)}), 1) for k in ({}, {"sin_nombre": True}))
    assert np.abs(a - b).max() > 50


@pytest.mark.parametrize("fmt", [animacion.VERTICAL, animacion.HORIZONTAL])
def test_los_nombres_del_mapa_quedan_dentro_y_lejos_del_subtitulo(ficha, fmt):
    d = escena("mapa", ruta=["Punta Arenas", "Isla Elefante"])
    a = imagen(video(ficha, {"tipo": "escena", "dibujo": d}, fmt=fmt), 2.95)
    blanco = np.argwhere((a > 248).all(-1))
    letras = blanco[(blanco[:, 0] < fmt.subtitulo + 40)]
    assert letras[:, 1].min() > 25 and letras[:, 1].max() < fmt.w - 25
    assert not ((a[fmt.subtitulo - 50:fmt.subtitulo + 45, fmt.w // 2 - 400:] > 248).all(-1)).any()


@pytest.mark.parametrize("fmt", [animacion.VERTICAL, animacion.HORIZONTAL])
def test_la_tarjeta_no_deja_franjas(ficha, fmt):
    """El tono y el fondo llegan a todos los bordes, sin saltos de color."""
    v = video(ficha, {"tipo": "tarjeta", "pregunta": False, "titulo_tarjeta": "X", "pcts": None, "activa": "A", "pie": "x", "marcas": [0]}, fmt=fmt)
    img = imagen(v, 1.5)
    assert np.abs(np.diff(img[:560 if fmt.h > fmt.w else 60, 8].sum(-1))).max() < 25 and img[:, -3].sum(-1).min() > 6


def test_el_subtitulo_no_tapa_las_caras_de_un_grupo_junto_a_un_barco(ficha):
    figuras, _ = animacion.colocar(escena(pers=["marineros"], objetos=["vapor"]), ficha["dibujo"], False)
    assert all(f.y - 900 * f.escala > animacion.VERTICAL.subtitulo + 45 for f in figuras)
