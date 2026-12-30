"""La puesta en escena: quién va dónde y qué se ve en cada momento."""
import copy

import numpy as np
import pytest

from clqs import animacion, datos, personajes
from clqs.dibujo import lienzo, pixeles
from clqs.motor import proyectar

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


CASOS = [(["pardo"], []), (["pardo"], ["vapor"]), (["pardo", "jefe"], []), (["pardo", "jefe", "shackleton"], ["bandera_chile"]),
         (["naufragos"], ["botes_refugio"]), (["naufragos", "pardo"], []), (["naufragos", "pardo", "jefe"], []), ([], ["vapor", "tempano"])]


@pytest.mark.parametrize("pers,objs", CASOS)
def test_nadie_queda_encima_de_otro(ficha, pers, objs):
    figuras, cosas = animacion.colocar(escena(pers=pers, objetos=objs), ficha["dibujo"])
    assert len(figuras) == sum(ficha["dibujo"]["elenco"][q].get("grupo", 1) for q in pers) and len(cosas) == len(objs)
    for i, a in enumerate(figuras):
        for b in figuras[:i]:
            assert np.hypot(a.x - b.x, a.z - b.z) > .42
    for c in cosas:
        assert all(c.z < f.z - .3 for f in figuras)


@pytest.mark.parametrize("pers,objs", CASOS)
@pytest.mark.parametrize("fmt", [animacion.VERTICAL, animacion.HORIZONTAL], ids=["vertical", "horizontal"])
@pytest.mark.parametrize("camara", ["acercar", "derecha"])
def test_todas_las_caras_quedan_dentro_del_cuadro(ficha, pers, objs, fmt, camara):
    """Durante todo el plano, cada cabeza está en pantalla y por debajo del subtítulo de dos renglones."""
    d = escena(pers=pers, objetos=objs, camara=camara)
    figuras, _ = animacion.colocar(d, ficha["dibujo"])
    for k in (0., .5, 1.):
        e = animacion.montar(d, ficha["dibujo"], 3 * k, k, 3 * k, fmt.w / fmt.h)
        for f in figuras:
            (x, y, z), = proyectar(e.camara, fmt.w / fmt.h, [(f.x, 1.6, f.z)])
            assert z > .4 and abs(x) < 1. and -.6 < y < .62, (f, k)


def test_la_camara_no_atraviesa_el_piso_ni_el_techo(ficha):
    for f in ACTIVAS:
        for e in [x for p in ("parte_1", "parte_2_real", "parte_2_alternativa") for x in datos.episodio(f["id"])[p]["escenas"]] if (datos.RAIZ / f"datos/episodios/{f['id']}.json").exists() else []:
            d = e["dibujo"]
            if d["lugar"] == "mapa" or d.get("iconos"):
                continue
            figuras, cosas = animacion.colocar(d, f["dibujo"])
            cam = animacion._filmar(d, figuras, cosas, animacion.elegir_plano(d, figuras), 9 / 16)
            assert cam.ojo[1] >= .25
            if animacion.LUGARES[d["lugar"]].interior:
                assert cam.ojo[1] <= 2.7 and abs(cam.ojo[0]) < 3.5 and cam.ojo[2] < 14, (f["id"], d)


def test_con_dos_personas_se_miran(ficha):
    (a, b), _ = animacion.colocar(escena(pers=["pardo", "jefe"]), ficha["dibujo"])
    assert a.x < b.x and a.giro > 0 > b.giro


def test_la_misma_escena_siempre_se_filma_igual(ficha):
    d = escena(pers=["pardo"])
    a, b = (animacion.montar(copy.deepcopy(d), ficha["dibujo"], 1., .5, 1., 9 / 16).camara for _ in range(2))
    assert a == b


def test_hay_planos_variados():
    planos = set()
    for f in ACTIVAS:
        if (datos.RAIZ / f"datos/episodios/{f['id']}.json").exists():
            for e in datos.episodio(f["id"])["parte_1"]["escenas"]:
                if e["dibujo"]["lugar"] != "mapa":
                    planos.add(animacion.elegir_plano(e["dibujo"], animacion.colocar(e["dibujo"], f["dibujo"])[0]))
    assert planos == {"general", "medio", "primer", "espalda"}


@pytest.mark.parametrize("f", ACTIVAS, ids=lambda f: f["id"])
@pytest.mark.parametrize("fmt", [animacion.VERTICAL, animacion.HORIZONTAL], ids=["vertical", "horizontal"])
def test_la_portada_y_la_votacion_de_cada_ficha_se_pintan(f, fmt):
    v = video(f, {"tipo": "tarjeta", "pregunta": True, "titulo_tarjeta": "¿QUÉ HABRÍAS HECHO TÚ?", "activa": "AB", "pie": "x", "marcas": [0, .5, 1, 1.5]},
              {"tipo": "tarjeta", "pregunta": False, "titulo_tarjeta": "GANÓ LA OPCIÓN A", "activa": "A", "pie": "x", "marcas": [3.]}, fmt=fmt)
    assert imagen(v, 2.2).std() > 20 and np.abs(imagen(v, 2.2) - imagen(v, 5.)).mean() > 3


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
    assert np.abs(imagen(v, .3) - imagen(v, 2.8)).mean() > 2.5


def test_el_mapa_muestra_la_ruta(ficha):
    d = escena("mapa", ruta=["Punta Arenas", "Isla Elefante"])
    v = video(ficha, {"tipo": "escena", "dibujo": d})
    assert np.abs(imagen(v, .1) - imagen(v, 2.9)).mean() > 1


def test_lo_imaginado_lleva_rotulo_y_lo_real_no(ficha):
    base = {"tipo": "escena", "dibujo": escena(pers=["pardo"])}
    a, b = (imagen(video(ficha, {**base, "sello": s, "hipotetica": bool(s)}), 1.5)[190:280] for s in ("", "ESCENARIO HIPOTÉTICO"))
    assert np.abs(a - b).mean() > 15


def test_los_subtitulos_salen_por_grupos_cortos_y_en_su_momento(ficha):
    palabras = [[("Luis", 0, .3), ("Pardo", .3, .8), ("decide", .8, 1.2), ("zarpar", 1.2, 1.6), ("solo.", 1.6, 2)], [("Fin.", 3, 3.5)]]
    g = animacion.grupos(palabras)
    assert all(len(" ".join(p for p, *_ in x)) <= 26 for x in g) and [p for x in g for p, *_ in x] == "Luis Pardo decide zarpar solo. Fin.".split()
    v = video(ficha, {"tipo": "escena", "dibujo": escena()}, {"tipo": "escena", "dibujo": escena()}, palabras=palabras)
    sin = v._replace(grupos=[])
    assert np.abs(imagen(v, 1) - imagen(sin, 1))[300:500].mean() > 5
    assert np.abs(imagen(v, 2.7) - imagen(sin, 2.7))[300:500].mean() < .05  # OpenGL puede cambiar un píxel suelto entre dos dibujos iguales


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
    v = video(ficha, {"tipo": "tarjeta", "pregunta": True, "titulo_tarjeta": "¿QUÉ?", "activa": "AB", "pie": "x", "marcas": [0, .5, 1]},
              fmt=animacion.HORIZONTAL)
    assert imagen(v, 2.5).std() > 20


def test_las_lineas_de_una_opcion_quedan_parejas():
    assert animacion.ajustar("ZARPAR CON LA YELCHO", 66, 590, 2)[1] == ["ZARPAR CON", "LA YELCHO"]


def test_la_opcion_ganadora_se_distingue_de_la_otra(ficha):
    a, b = (imagen(video(ficha, {"tipo": "tarjeta", "pregunta": False, "titulo_tarjeta": f"GANÓ LA OPCIÓN {x}", "activa": x, "pie": "x", "marcas": [0]}), 2.) for x in "AB")
    assert a[640:800, 100:980].mean() > b[640:800, 100:980].mean() + 8 and b[870:1030, 100:980].mean() > a[870:1030, 100:980].mean() + 8


def test_los_titulos_en_mayusculas_pasan_a_frase():
    assert animacion.frase("¿QUÉ HABRÍAS HECHO TÚ?") == "¿Qué habrías hecho tú?" and animacion.frase("GANÓ LA OPCIÓN B") == "Ganó la opción B"


def test_un_grupo_no_termina_en_una_palabra_vacia():
    palabras = [[(p, i * .3, i * .3 + .3) for i, p in enumerate("Miles de personas bajan caminando hasta el puerto de Iquique para pedir una respuesta.".split())]]
    g = animacion.grupos(palabras)
    assert all(x[-1][0].lower() not in ("de", "el", "una", "para") for x in g)


@pytest.mark.parametrize("fmt", [animacion.VERTICAL, animacion.HORIZONTAL])
def test_los_nombres_del_mapa_quedan_dentro_y_lejos_del_subtitulo(ficha, fmt):
    d = escena("mapa", ruta=["Punta Arenas", "Isla Elefante"])
    a = imagen(video(ficha, {"tipo": "escena", "dibujo": d}, fmt=fmt), 2.95)
    blanco = np.argwhere((a > 248).all(-1))
    assert len(blanco) > 200 and blanco[:, 1].min() > 25 and blanco[:, 1].max() < fmt.w - 25
    assert blanco[:, 0].min() > fmt.subtitulo + 100


@pytest.mark.parametrize("fmt", [animacion.VERTICAL, animacion.HORIZONTAL])
def test_la_tarjeta_no_deja_franjas(ficha, fmt):
    """El tono y el fondo llegan a todos los bordes, sin saltos de color."""
    v = video(ficha, {"tipo": "tarjeta", "pregunta": False, "titulo_tarjeta": "X", "activa": "A", "pie": "x", "marcas": [0]}, fmt=fmt)
    img = imagen(v, 1.5)
    assert img[:, 3].std() > .5 and (img[:, -3].sum(-1) > 3).mean() > .9
