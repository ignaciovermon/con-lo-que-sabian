import pytest

from clqs import imagenes


@pytest.mark.parametrize("licencia,vale", [
    ("Public domain", True), ("CC0", True), ("CC BY 4.0", True), ("CC BY 2.0", True), ("PD-US", True),
    ("No restrictions", True), ("CC BY-SA 4.0", False), ("CC BY-NC 2.0", False), ("CC BY-ND 2.0", False),
    ("GFDL", False), ("Fair use", False), ("", False),
])
def test_filtro_de_licencias(licencia, vale):
    assert imagenes.licencia_permitida(licencia) is vale


def pagina(titulo, licencia="Public domain", ancho=2000, alto=1500, mime="image/jpeg", orden=1):
    return {"title": f"File:{titulo}", "index": orden, "imageinfo": [{
        "thumburl": f"https://upload.wikimedia.org/{titulo}", "width": ancho, "height": alto, "mime": mime,
        "descriptionurl": f"https://commons.wikimedia.org/wiki/File:{titulo}",
        "extmetadata": {"LicenseShortName": {"value": licencia}, "Artist": {"value": '<a href="x">Ana&nbsp;Paz</a>'}}}]}


def test_candidatas_en_orden_y_solo_utilizables():
    r = imagenes.candidatas({"query": {"pages": {
        "1": pagina("b.jpg", orden=2), "2": pagina("a.jpg", orden=1), "3": pagina("chica.jpg", ancho=300, alto=200),
        "4": pagina("sa.jpg", "CC BY-SA 3.0"), "5": pagina("doc.pdf", mime="application/pdf")}}})
    assert [x["titulo"] for x in r] == ["a.jpg", "b.jpg"]
    assert r[0]["autor"] == "Ana Paz"


def test_sin_resultados():
    assert imagenes.candidatas({"batchcomplete": ""}) == []


def foto(url, texto="Titanic bridge 1912", **mas):
    return {"url": url, "texto": texto, "titulo": url, "autor": "", "anio": "", **mas}


CAIDO = imagenes.ErrorRed("ocupado")


def buscador(monkeypatch, busqueda, articulos=()):
    pedidas = []

    def buscar(q):
        pedidas.append(q)
        r = busqueda(q) if callable(busqueda) else busqueda.get(q, [])
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(imagenes, "buscar", buscar)
    monkeypatch.setattr(imagenes, "de_articulos", lambda t: list(articulos))
    return imagenes.buscador({"articulos": ["x"], "consultas_imagen": [], "anio": 1912}), pedidas


def test_elegir_no_repite(monkeypatch):
    elegir, _ = buscador(monkeypatch, {"Titanic bridge": [foto("u1"), foto("u2")]})
    assert elegir(["Titanic bridge"], {"u1"})["url"] == "u2"


def test_elegir_acorta_la_consulta_si_no_hay_nada(monkeypatch):
    elegir, pedidas = buscador(monkeypatch, {"Titanic 1912 bridge": [foto("u1")]})
    assert elegir(["Titanic 1912 bridge night"], set())["url"] == "u1"
    assert pedidas[0] == "Titanic 1912 bridge night"


def test_con_el_buscador_caido_usa_la_foto_del_articulo_que_mejor_coincide(monkeypatch):
    elegir, _ = buscador(monkeypatch, lambda q: CAIDO, [foto("barco", "Titanic at sea"), foto("lord", "Captain Stanley Lord portrait")])
    assert elegir(["Stanley Lord captain Californian"], set())["url"] == "lord"


def test_deja_de_insistir_a_un_buscador_caido(monkeypatch):
    elegir, pedidas = buscador(monkeypatch, lambda q: CAIDO, [foto(str(i)) for i in range(30)])
    for i in range(20):
        elegir([f"consulta {i} larga"], set())
    assert len(pedidas) <= 3


def test_elegir_devuelve_none_si_no_hay_nada(monkeypatch):
    elegir, _ = buscador(monkeypatch, {})
    assert elegir(["nada"], set()) is None


def test_si_todo_esta_caido_es_un_error(monkeypatch):
    elegir, _ = buscador(monkeypatch, lambda q: CAIDO)
    with pytest.raises(imagenes.ErrorRed):
        elegir(["nada"], set())


def test_cada_suceso_tiene_articulos():
    from clqs import datos
    assert all(len(f["articulos"]) >= 2 for f in datos.fichas().values() if f["estado"] != "falta_segunda_fuente")


def test_creditos_solo_los_que_se_deben_citar_sin_repetir():
    fotos = [{"licencia": "CC BY 4.0", "autor": "Ana", "titulo": "x"}] * 2 + [{"licencia": "Public domain", "autor": "Z", "titulo": "y"}]
    assert imagenes.creditos(fotos) == "Imágenes: Ana (CC BY 4.0) y archivo de dominio público, vía Wikimedia Commons. Recortadas y viradas de color."


class Respuesta:
    def __init__(self, cuerpo):
        self.cuerpo = cuerpo

    def json(self):
        return self.cuerpo


OCUPADO = Respuesta({"error": {"code": "cirrussearch-too-busy-error", "info": "Search is currently too busy"}})


def test_buscador_ocupado_se_reintenta(monkeypatch):
    cola = [OCUPADO, Respuesta({"query": {"pages": {"1": pagina("a.jpg")}}})]
    monkeypatch.setattr(imagenes, "pedir", lambda *a, **k: cola.pop(0))
    monkeypatch.setattr(imagenes.time, "sleep", lambda s: None)
    assert len(imagenes.buscar("reintento")) == 1


def test_buscador_siempre_ocupado_es_un_error_y_no_cero_fotos(monkeypatch):
    monkeypatch.setattr(imagenes, "pedir", lambda *a, **k: OCUPADO)
    monkeypatch.setattr(imagenes.time, "sleep", lambda s: None)
    with pytest.raises(imagenes.ErrorRed):
        imagenes.buscar("ocupado")


def test_pide_un_tamano_que_wikimedia_acepta():
    # Los demás anchos responden 400; ver mediawiki.org/wiki/Common_thumbnail_sizes
    assert imagenes.DATOS_FOTO["iiurlwidth"] in (960, 1280, 1920)


def test_una_descarga_que_no_es_imagen_no_queda_guardada(proyecto, monkeypatch):
    monkeypatch.setattr(imagenes, "RAIZ", proyecto)
    monkeypatch.setattr(imagenes.time, "sleep", lambda s: None)
    monkeypatch.setattr(imagenes, "pedir", lambda *a, **k: type("R", (), {"content": b"<html>error"})())
    with pytest.raises(imagenes.ErrorRed):
        imagenes.descargar({"url": "https://x/y.jpg"})
    assert not list((proyecto / "cache").glob("*"))


O = "https://upload.wikimedia.org/wikipedia/commons/7/78/Lord%2C_1912.jpg"


@pytest.mark.parametrize("url,ancho,esperado", [
    (O + "?utm_source=x", 1100, "https://upload.wikimedia.org/wikipedia/commons/thumb/7/78/Lord%2C_1912.jpg/960px-Lord%2C_1912.jpg"),
    (O, 700, "https://upload.wikimedia.org/wikipedia/commons/thumb/7/78/Lord%2C_1912.jpg/500px-Lord%2C_1912.jpg"),
    (O.replace("commons/", "commons/thumb/") + "/1280px-Lord%2C_1912.jpg?utm=1", 4000,
     "https://upload.wikimedia.org/wikipedia/commons/thumb/7/78/Lord%2C_1912.jpg/1280px-Lord%2C_1912.jpg"),
])
def test_nunca_pide_originales_sino_miniaturas_de_la_lista(url, ancho, esperado):
    assert imagenes.miniatura(url, ancho) == esperado


def test_prefiere_una_foto_pertinente_del_articulo_a_una_busqueda_recortada(monkeypatch):
    elegir, _ = buscador(monkeypatch, {"Morse signal lamp": [foto("marineros", "Morse signal lamp")]}, [foto("lampara", "Morse lamp")])
    assert elegir(["Morse signal lamp ship"], set())["url"] == "lampara"


def test_una_foto_negada_no_se_vuelve_a_pedir(proyecto, monkeypatch):
    pedidos = []

    def negar(*a, **k):
        pedidos.append(1)
        raise imagenes.ErrorRed("429", 429)
    monkeypatch.setattr(imagenes, "RAIZ", proyecto)
    monkeypatch.setattr(imagenes.time, "sleep", lambda s: None)
    monkeypatch.setattr(imagenes, "pedir", negar)
    for _ in range(3):
        with pytest.raises(imagenes.ErrorRed):
            imagenes.descargar({"url": "https://x/negada.jpg"})
    assert len(pedidos) == 1


@pytest.mark.parametrize("mala", [
    foto("flores", "The American florist trade journal"),
    foto("marinero", "Titanic bridge", anio="2002-06-23"),
    foto("libro", "Titanic bridge", autor="Internet Archive Book Images"),
])
def test_descarta_resultados_ajenos_al_tema_o_a_la_epoca(monkeypatch, mala):
    elegir, _ = buscador(monkeypatch, {"Titanic bridge": [mala, foto("buena")]})
    assert elegir(["Titanic bridge"], set())["url"] == "buena"


def test_las_fotos_modernas_del_articulo_tampoco_entran(monkeypatch):
    elegir, _ = buscador(monkeypatch, {}, [foto("restos", "Titanic wreck", anio="2004"), foto("epoca", "deck", anio="1912")])
    assert elegir(["Titanic wreck"], set())["url"] == "epoca"


def test_gana_la_mas_pertinente_venga_de_donde_venga(monkeypatch):
    consulta = "Marconi wireless room ship"
    elegir, _ = buscador(monkeypatch, {consulta: [foto("sala", "Titanic Marconi wireless radio room")]},
                         [foto("barco", "Ship with a room")])
    assert elegir([consulta], set())["url"] == "sala"
