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


def test_elegir_no_repite_y_acorta_la_consulta():
    pedidas = []

    def buscar(q):
        pedidas.append(q)
        return [{"url": "u1"}, {"url": "u2"}] if q == "Titanic 1912" else []
    assert imagenes.elegir(["Titanic 1912 bridge night"], {"u1"}, buscar)["url"] == "u2"
    assert pedidas[0] == "Titanic 1912 bridge night"


def test_elegir_devuelve_none_si_no_hay_nada():
    assert imagenes.elegir(["nada"], set(), lambda q: []) is None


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
