from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from clqs import datos, flujo, turno
from tests.test_flujo import aprobar_uno, s  # noqa: F401


def a_las(h, m=0, dia=28):
    return datetime(2026, 12, dia, h, m, tzinfo=ZoneInfo("America/Santiago"))


@pytest.mark.parametrize("tarea, hora, toca", [("publicar", 18, False), ("publicar", 19, True), ("publicar", 23, True),
                                               ("preparar", 7, False), ("preparar", 8, True)])
def test_no_corre_antes_de_su_hora(proyecto, tarea, hora, toca):
    assert turno.toca(tarea, a_las(hora)) is toca


def test_corre_una_sola_vez_al_dia_en_hora_de_chile(proyecto):
    turno.anotar("publicar", a_las(22, 30))
    assert not turno.toca("publicar", a_las(23, 50))
    assert turno.toca("preparar", a_las(23, 50))
    assert turno.toca("publicar", a_las(19, 5, dia=29))


def test_un_intento_atrasado_de_madrugada_salva_el_dia(proyecto):
    turno.anotar("publicar", a_las(20))
    assert not turno.toca("publicar", a_las(1, dia=29))
    assert turno.toca("publicar", a_las(1, dia=30))  # el 29 no salió
    turno.anotar("publicar", a_las(1, dia=30))
    assert not turno.toca("publicar", a_las(2, 50, dia=30)) and not turno.toca("publicar", a_las(3, 10, dia=30))
    assert turno.toca("publicar", a_las(19, dia=30))
    assert datos.CONFIG["horas_votacion"] <= 16  # de las 3:00 a las 19:00 la votación alcanza a cerrar


def test_las_tareas_se_anotan_al_terminar_bien(s, monkeypatch):  # noqa: F811
    aprobar_uno(s)
    flujo.publicar(s)
    hoy = turno.dia(turno.ahora())
    assert datos.leer_estado()["hechas"] == {"preparar": hoy, "publicar": hoy}


def test_una_tarea_que_se_cae_no_queda_como_hecha(s, monkeypatch):  # noqa: F811
    aprobar_uno(s)

    def cae(*a):
        raise RuntimeError("corte")
    s.renderizar = cae
    with pytest.raises(RuntimeError):
        flujo.publicar(s)
    assert "publicar" not in datos.leer_estado()["hechas"]
