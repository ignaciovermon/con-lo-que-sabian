"""Reglas de rigor que toda ficha debe cumplir antes de producirse."""
import pytest

from clqs import datos, imagenes, montaje

LISTAS = [f for f in datos.fichas().values() if f["estado"] != "falta_segunda_fuente"]


@pytest.mark.parametrize("f", LISTAS, ids=lambda f: f["id"])
def test_ficha_completa_y_con_fuentes(f):
    ids = {x["id"] for x in f["fuentes"]}
    assert len({x["url"].split("/")[2] for x in f["fuentes"]}) >= 2, "dos fuentes de sitios distintos"
    assert all(x["url"].startswith("https://") for x in f["fuentes"])
    assert all(h["fuentes"] and set(h["fuentes"]) <= ids for h in f["hechos"])
    assert ids == {x for h in f["hechos"] for x in h["fuentes"]}
    assert sum(len(h["fuentes"]) > 1 for h in f["hechos"]) >= 2, "lo esencial, en dos fuentes"
    assert f["opcion_real"] in "AB" and len(f["lo_que_sabia"]) >= 3 and f["disputas"] and f["consultas_imagen"]
    for opcion in (f["opcion_a"], f["opcion_b"]):
        fuente, texto = montaje._ajustar(opcion, 92, 520, 180)
        assert fuente.size >= 52, f"no cabe en la tarjeta: {opcion}"


def test_una_ficha_antigua_puede_usar_imagenes_posteriores(monkeypatch):
    foto = {"url": "u", "titulo": "Vesuvius painting", "texto": "", "autor": "", "anio": "1821"}
    monkeypatch.setattr(imagenes, "de_articulos", lambda t: [foto])
    monkeypatch.setattr(imagenes, "buscar", lambda q: [])
    ficha = {"anio": 79, "articulos": ["x"]}
    assert imagenes.buscador(ficha)(["Vesuvius painting"], set()) is None
    assert imagenes.buscador({**ficha, "imagenes_hasta": 1920})(["Vesuvius painting"], set()) == foto


def test_cuenta_las_fotos_utiles_de_cada_ficha(monkeypatch):
    fotos = [{"url": str(i), "titulo": "", "texto": "", "autor": "", "anio": a} for i, a in enumerate(("1912", "2004", ""))]
    monkeypatch.setattr(imagenes, "de_articulos", lambda t: fotos)
    assert len(imagenes.utiles({"anio": 1912, "articulos": ["x"]})) == 2


def test_solo_se_producen_fichas_activas(monkeypatch):
    from clqs import flujo
    monkeypatch.setattr(datos, "fichas", lambda: {k: {"id": k, "estado": e} for k, e in (
        ("a", "pendiente_revision_humana"), ("b", "en_pausa"), ("c", "falta_segunda_fuente"))})
    assert [f["id"] for f in flujo.disponibles({})] == ["a"]


def test_las_historias_extranjeras_estan_en_pausa():
    activas = [k for k, f in datos.fichas().items() if f["estado"] == "pendiente_revision_humana"]
    assert activas == ["yelcho-1916"]
