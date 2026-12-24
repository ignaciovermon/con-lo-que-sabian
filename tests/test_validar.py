import copy

import pytest

from clqs import datos
from clqs.validar import validar


def errores(ep, ficha):
    return "\n".join(validar(ep, ficha)[0])


def test_el_episodio_de_ejemplo_es_valido(ep, ficha):
    assert errores(ep, ficha) == ""


BUENO = {"lugar": "puerto", "personajes": [{"quien": "pardo", "gesto": "quieto", "cara": "serio"}], "objetos": ["vapor"],
         "clima": "despejado", "tono": "neutro", "camara": "acercar"}


@pytest.mark.parametrize("cambio,motivo", [
    ({"lugar": "ciudad"}, "no permitido"),
    ({"lugar": "mar"}, "dónde pisar"),
    ({"lugar": "oficina"}, "no puede estar"),
    ({"objetos": ["perforadora"]}, "no permitido"),
    ({"objetos": ["radio"]}, "icono"),
    ({"personajes": [{"quien": "lautaro", "gesto": "quieto", "cara": "serio"}]}, "fuera del elenco"),
    ({"personajes": [{"quien": "pardo", "gesto": "baila", "cara": "serio"}]}, "gesto"),
    ({"personajes": [{"quien": "pardo", "gesto": "quieto", "cara": "serio", "lleva": "espada"}]}, "en la mano"),
    ({"personajes": [{"quien": "naufragos", "gesto": "quieto", "cara": "serio"}, {"quien": "marineros", "gesto": "quieto", "cara": "serio"}]}, "un grupo"),
    ({"personajes": [], "objetos": []}, "vacía"),
    ({"cartel": "1.000 BARCOS"}, "cartel con cifras"),
    ({"clima": "tornado"}, "clima"),
    ({"lugar": "mapa", "personajes": [], "objetos": [], "ruta": ["Lima"]}, "ruta"),
    ({"sobra": 1}, "dibujo debe llevar"),
])
def test_rechaza_puestas_en_escena_imposibles(ep, ficha, cambio, motivo):
    ep["parte_1"]["escenas"][3]["dibujo"] = {**copy.deepcopy(BUENO), **cambio}
    assert motivo in errores(ep, ficha)


@pytest.mark.parametrize("basura", [None, [], "puerto", {}])
def test_un_dibujo_sin_forma_es_un_error_y_no_un_fallo(ep, ficha, basura):
    ep["parte_1"]["escenas"][3]["dibujo"] = basura
    assert "dibujo debe llevar" in errores(ep, ficha)


def test_no_se_repite_el_mismo_cuadro_ni_tres_veces_el_lugar(ep, ficha):
    e = ep["parte_1"]["escenas"]
    e[4]["dibujo"] = copy.deepcopy(e[3]["dibujo"])
    assert "repite" in errores(ep, ficha)
    e[4]["dibujo"], e[5]["dibujo"] = {**BUENO}, {**BUENO, "objetos": []}
    assert "tercera escena seguida" in errores(ep, ficha)


def futuro(ep):
    ficha = {**datos.fichas()["yelcho-1916"], "tipo": "futuro"}
    ep["parte_2_real"]["escenas"][0].update(texto_voz="Esto es un escenario, no una predicción.", texto_subtitulo="Esto es un escenario, no una predicción.")
    t = "Esto es un escenario, no una predicción. Si eligiéramos B…"
    ep["parte_2_alternativa"]["escenas"][0].update(texto_voz=t, texto_subtitulo=t)
    return ficha


def test_un_escenario_de_futuro_se_declara_en_las_dos_ramas(ep):
    ficha = futuro(ep)
    ep["parte_1"]["escenas"][2]["hipotetica"] = True
    assert errores(ep, ficha) == ""
    ep["parte_2_real"]["escenas"][0]["texto_voz"] = "Todo cambia en pocos años."
    assert "predicción" in errores(ep, ficha)


@pytest.mark.parametrize("lugar,objeto,cabe", [("oficina", "caballo", False), ("casa_actual", "camion_aljibe", False), ("oficina", "cajas", True),
                                               ("mina", "capsula", True), ("cubierta", "canon", True), ("puerto", "vapor", True), ("campo", "vapor", False),
                                               ("campo", "caballo", True), ("costa", "desaladora", True), ("ciudad", "desaladora", False), ("oficina", "radio", False)])
def test_cada_objeto_va_donde_puede_estar(lugar, objeto, cabe):
    from clqs.escenarios import admite
    assert admite(lugar, objeto) is cabe
