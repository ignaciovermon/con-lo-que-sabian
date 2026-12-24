"""Reglas de rigor que toda ficha debe cumplir antes de producirse."""
import pytest

from clqs import animacion, datos, escenarios, objetos, personajes
from clqs.validar import validar_dibujo

LISTAS = [f for f in datos.fichas().values() if f["estado"] != "falta_segunda_fuente"]
ACTIVAS = [f for f in LISTAS if f["estado"] == "pendiente_revision_humana"]


@pytest.mark.parametrize("f", LISTAS, ids=lambda f: f["id"])
def test_ficha_completa_y_con_fuentes(f):
    ids = {x["id"] for x in f["fuentes"]}
    assert len({x["url"].split("/")[2] for x in f["fuentes"]}) >= 2, "dos fuentes de sitios distintos"
    assert all(x["url"].startswith("https://") for x in f["fuentes"])
    assert all(h["fuentes"] and set(h["fuentes"]) <= ids for h in f["hechos"])
    assert ids == {x for h in f["hechos"] for x in h["fuentes"]}
    assert sum(len(h["fuentes"]) > 1 for h in f["hechos"]) >= 2, "lo esencial, en dos fuentes"
    assert f["opcion_real"] in "AB" and len(f["lo_que_sabia"]) >= 3 and f["disputas"]


@pytest.mark.parametrize("f", ACTIVAS, ids=lambda f: f["id"])
def test_ficha_lista_para_dibujar(f):
    d = f["dibujo"]
    assert len(d["titulo"]) <= 14 and set(d["lugares"]) <= set(escenarios.LUGARES) - {"mapa"} and set(d["objetos"]) <= set(objetos.OBJETOS)
    assert all(personajes.crear(p) for p in d["elenco"].values()) and all(2 <= p["grupo"] <= 5 for p in d["elenco"].values() if "grupo" in p)
    assert validar_dibujo(d["portada"], f) == [] and len(d["portada"]["personajes"]) == 1
    sitios = [escenarios.LUGARES[x] for x in d["lugares"]]
    for o in d["objetos"]:
        capa = objetos.OBJETOS[o].capa
        assert capa in ("mano", "icono") or any(getattr(s, capa) for s in sitios), f"{o} no cabe en ningún lugar"
    for opcion in (f["opcion_a"], f["opcion_b"]):
        tam, lineas = animacion.ajustar(opcion.upper(), 66, animacion.OPCION_ANCHO_PCT, 2)
        assert tam >= 42, f"no cabe en la tarjeta: {opcion}"


def test_los_escenarios_de_futuro_se_apoyan_en_proyecciones_y_lo_dicen():
    futuros = [f for f in ACTIVAS if f.get("tipo") == "futuro"]
    assert len(futuros) == 2
    for f in futuros:
        assert f["anio"] > 2026 and any("proyec" in h["texto"] for h in f["hechos"]) and "predicción" in " ".join(f["disputas"])


def test_solo_se_producen_fichas_activas(monkeypatch):
    from clqs import flujo
    monkeypatch.setattr(datos, "fichas", lambda: {k: {"id": k, "estado": e} for k, e in (
        ("a", "pendiente_revision_humana"), ("b", "en_pausa"), ("c", "falta_segunda_fuente"))})
    assert [f["id"] for f in flujo.disponibles({})] == ["a"]


def test_solo_quedan_activas_las_historias_de_chile():
    ids = [f["id"] for f in ACTIVAS]
    assert len(ids) == 12 and ids[0] == "yelcho-1916" and "californian-1912" not in ids
    assert not {f["anio"] for f in ACTIVAS} & {1973, 1988, 2019}  # la política reciente queda para más adelante
