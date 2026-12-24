"""Cada dibujo del catálogo se prueba de verdad: se pinta y se mira que haya algo."""
import numpy as np
import pytest

from clqs import escenarios, objetos, personajes
from clqs.dibujo import H, W, lienzo, pixeles

TODOS_LOS_TRAJES = sorted(personajes.TRAJES)


def pintar(f, w=W, h=H):
    s = lienzo(w, h)
    c = s.getCanvas()
    c.clear(0xFF00FF00)
    f(c)
    return pixeles(s)


def verde(img):
    return (img[..., :3] == (0, 255, 0)).all(-1)


@pytest.mark.parametrize("nombre", sorted(set(escenarios.LUGARES) - {"mapa"}))
@pytest.mark.parametrize("ventana", [(W, H, 1, 540, 960), (1920, 1080, .86, 540, 1270)], ids=["vertical", "horizontal"])
def test_cada_lugar_llena_el_cuadro(nombre, ventana):
    w, h, z, x, y = ventana

    def f(c):
        c.translate(w / 2, h / 2)
        c.scale(z, z)
        c.translate(-x, -y)
        escenarios.LUGARES[nombre].dibujar(c, 1.3)
    img = pintar(f, w, h)
    assert not verde(img).any() and img[..., :3].std() > 12


@pytest.mark.parametrize("nombre", sorted(objetos.OBJETOS))
def test_cada_objeto_se_ve_y_cabe_en_su_medida(nombre):
    o = objetos.OBJETOS[nombre]

    def f(c):
        c.translate(540, 1200)
        o.dibujar(c, 1.0)
    puntos = np.argwhere(pintar(f)[..., 1].astype(int) - pintar(f)[..., 0] < 60)  # sin contar el resplandor
    ancho = np.ptp(puntos[:, 1])
    assert len(puntos) > 1500 and o.ancho * .5 < ancho < o.ancho * 1.3


@pytest.mark.parametrize("traje", TODOS_LOS_TRAJES)
def test_cada_traje_se_dibuja_de_pie_y_sin_salirse(traje):
    p = personajes.crear({"traje": traje})
    puntos = np.argwhere(~verde(pintar(lambda c: personajes.persona(c, p, 540, 1700, 1, .5))))
    assert 900 < np.ptp(puntos[:, 0]) < 1350 and np.ptp(puntos[:, 1]) < 620


def test_los_trajes_se_distinguen_entre_si():
    vistas = {pintar(lambda c: personajes.persona(c, personajes.crear({"traje": t}), 540, 1700, 1, .5)).tobytes() for t in TODOS_LOS_TRAJES}
    assert len(vistas) == len(TODOS_LOS_TRAJES)


@pytest.mark.parametrize("campo,opciones", [("gesto", personajes.GESTOS), ("cara", personajes.CARAS)])
def test_cada_gesto_y_cara_cambia_el_dibujo(campo, opciones):
    p = personajes.crear({"traje": "civil_1900"})
    base = {"gesto": "quieto", "cara": "serio"}
    vistas = {pintar(lambda c: personajes.persona(c, p, 540, 1700, 1, .5, **{**base, campo: o})).tobytes() for o in opciones}
    assert len(vistas) == len(opciones)


def test_un_grupo_no_son_clones():
    g = personajes.grupo({"traje": "obrero_1960", "grupo": 5})
    assert len(g) == 5 and len({(p.piel, p.pelo, p.abrigo) for p in g}) == 5


def test_un_traje_o_dato_desconocido_se_rechaza():
    with pytest.raises(ValueError, match="astronauta"):
        personajes.crear({"traje": "astronauta"})
    with pytest.raises(ValueError, match="sombrilla"):
        personajes.crear({"traje": "civil_1900", "sombrilla": 1})


def test_el_mapa_encuadra_todos_los_puntos_de_la_ruta():
    puntos = {"Pauillac": [45.2, -0.75], "Valparaíso": [-33.04, -71.63]}
    proy, _ = escenarios.encuadre([puntos["Pauillac"], puntos["Valparaíso"]])
    for lat, lon in puntos.values():
        x, y = proy(lat, lon)
        assert 100 < x < 980 and 420 < y < 1200


def test_el_mapa_pone_el_norte_arriba_y_dibuja_tierra():
    proy, _ = escenarios.encuadre([[-53.16, -70.91], [-61.1, -55.2]])
    assert proy(-50, -70)[1] < proy(-60, -70)[1] and proy(-55, -75)[0] < proy(-55, -60)[0]
    img = pintar(lambda c: escenarios.mapa(c, 1, 1, {"Punta Arenas": [-53.16, -70.91], "Isla Elefante": [-61.1, -55.2]},
                                           ["Punta Arenas", "Isla Elefante"]))
    assert len(np.unique(img.reshape(-1, 4)[::7], axis=0)) > 20 and not verde(img).any()
