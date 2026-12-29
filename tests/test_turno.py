from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from clqs import datos, flujo, turno
from tests.test_flujo import aprobar_uno, s  # noqa: F401


def a_las(h, m=0, dia=28):
    return datetime(2026, 12, dia, h, m, tzinfo=ZoneInfo("America/Santiago"))


def con_trabajo(publicaciones=()):
    datos.guardar_estado({**datos.leer_estado(), "publicaciones": [p.isoformat() for p in publicaciones],
                          "episodios": {"x": {"estado": "aprobado", "piezas": []}}})


@pytest.mark.parametrize("hora, toca", [(7, False), (8, True), (23, True)])
def test_preparar_corre_una_vez_al_dia_desde_su_hora(proyecto, hora, toca):
    assert turno.toca("preparar", a_las(hora)) is toca
    turno.anotar("preparar", a_las(8))
    assert not turno.toca("preparar", a_las(hora)) and turno.toca("preparar", a_las(8, dia=29))


@pytest.mark.parametrize("hora, hechas, toca", [
    (11, [], False), (12, [], True), (15, [12], False), (16, [12], True), (19, [12, 16], False), (20, [12, 16], True),
    (23, [12, 16, 20], False), (20, [], True)])
def test_publica_tres_veces_al_dia(proyecto, hora, hechas, toca):
    con_trabajo([a_las(h) for h in hechas])
    assert turno.toca("publicar", a_las(hora, 30)) is toca


def test_los_intentos_atrasados_no_publican_todo_junto(proyecto):
    con_trabajo([a_las(20, 10)])
    assert not turno.toca("publicar", a_las(21, 30)) and turno.toca("publicar", a_las(21, 45))


def test_un_intento_atrasado_de_madrugada_salva_el_dia(proyecto):
    con_trabajo([a_las(13), a_las(17)])
    assert turno.toca("publicar", a_las(1, dia=29))
    con_trabajo([a_las(13), a_las(17), a_las(1, dia=29)])
    assert not turno.toca("publicar", a_las(2, 50, dia=29)) and turno.toca("publicar", a_las(12, dia=29))
    assert datos.CONFIG["horas_votacion"] <= 16  # de las 20:00 a las 12:00 la votación alcanza a cerrar


def pieza(hora, dia, ids):
    return {"parte": "parte_1", "fecha": a_las(hora, dia=dia).isoformat(), "ids": ids}


@pytest.mark.parametrize("episodio, hay", [
    ({"estado": "aprobado", "piezas": []}, True), ({"estado": "en_revision", "piezas": []}, False),
    ({"estado": "parte_1_publicada", "piezas": [pieza(20, 28, {"youtube": "a"})]}, True),
    ({"estado": "parte_1_publicada", "piezas": [pieza(9, 29, {"youtube": "a"})]}, False),
    ({"estado": "aprobado", "piezas": [pieza(9, 29, {})]}, True), ({"estado": "terminado", "piezas": [pieza(9, 28, {"youtube": "a"})]}, False)])
def test_sin_nada_que_publicar_no_gasta_minutos(proyecto, episodio, hay):
    datos.guardar_estado({**datos.leer_estado(), "episodios": {"x": episodio}})
    assert turno.toca("publicar", a_las(12, dia=29)) is hay


def test_las_tareas_se_anotan_al_terminar_bien(s, monkeypatch):  # noqa: F811
    aprobar_uno(s)
    flujo.publicar(s)
    e = datos.leer_estado()
    assert e["hechas"] == {"preparar": turno.dia(turno.ahora())} and len(e["publicaciones"]) == 1
    flujo.publicar(s)  # nada más que publicar: no gasta un turno
    assert len(datos.leer_estado()["publicaciones"]) == 1


def test_una_tarea_que_se_cae_no_queda_como_hecha(s, monkeypatch):  # noqa: F811
    aprobar_uno(s)

    def cae(*a):
        raise RuntimeError("corte")
    s.renderizar = cae
    with pytest.raises(RuntimeError):
        flujo.publicar(s)
    assert not datos.leer_estado().get("publicaciones")
