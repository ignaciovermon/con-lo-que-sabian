import json

import pytest

from clqs import datos, flujo, turno
from clqs.red import ErrorRed
from clqs.redes import instagram, tiktok, youtube
from tests.test_flujo import ID, aprobar_uno, s  # noqa: F401
from tests.test_redes import R, buffer, claves, g, guiado  # noqa: F401


class Medida:
    def __init__(self, seguidores, numeros):
        self._s, self._n = seguidores, numeros

    def seguidores(self):
        return self._s

    def numeros(self, ids):
        if isinstance(self._n, Exception):
            raise self._n
        return self._n


@pytest.fixture
def publicado(s):  # noqa: F811
    aprobar_uno(s)
    flujo.publicar(s)
    e = datos.leer_estado()
    e["episodios"][ID]["piezas"][0]["ids"] = {"youtube": "y1", "instagram": "i1", "tiktok": "t1", "facebook": "dudoso"}
    datos.guardar_estado(e)
    s.redes = {"youtube": Medida(12, {"y1": {"vistas": 100, "likes": 1, "compartidos": None}}),
               "instagram": Medida(5, ErrorRed("sin permiso")), "tiktok": Medida(None, {}), "facebook": Medida(3, {})}
    return s


def test_reporte_por_red_sin_inventar_lo_que_falta(publicado):
    flujo.reporte(publicado)
    t = publicado.bot.textos[-1]
    assert "YOUTUBE · 12 suscriptores\n" in t and "parte 1: 100 vistas, 1 like, compartidos sin dato" in t
    assert "INSTAGRAM · 5 seguidores" in t and "sin permiso" in t
    assert "TIKTOK · seguidores: la red no me da este dato" in t and "todavía sin datos" in t
    assert "FACEBOOK · 3 seguidores\nTodavía no hay videos" in t  # el dudoso no se consulta
    assert datos.leer_estado()["hechas"]["reporte"] == turno.dia(turno.ahora())


def test_reporte_compara_con_el_dia_anterior(publicado):
    datos.guardar("datos/reporte.json", {"2020-01-01": {"youtube": {"seguidores": 9}, "instagram": {"seguidores": 5}}})
    flujo.reporte(publicado)
    flujo.reporte(publicado)  # repetirlo el mismo día no cambia la comparación
    t = publicado.bot.textos[-1]
    assert "12 suscriptores (+3)" in t and "5 seguidores (igual)" in t
    assert len(datos.leer("datos/reporte.json")) == 2


def test_el_singular_y_los_ceros_de_verdad(publicado):
    publicado.redes = {"youtube": Medida(1, {"y1": {"vistas": 1, "likes": 0, "compartidos": 1}})}
    flujo.reporte(publicado)
    assert "YOUTUBE · 1 suscriptor\n" in publicado.bot.textos[-1] and "1 vista, 0 likes, 1 compartido" in publicado.bot.textos[-1]


def test_youtube_suma_los_compartidos_de_analytics(monkeypatch):
    guiado(monkeypatch, youtube, R({"items": [{"id": "a", "statistics": {"viewCount": "9", "likeCount": "2"}},
                                              {"id": "b", "statistics": {"viewCount": "1"}}]}), R({"rows": [["a", 9, 4]]}))
    assert youtube.numeros(["a", "b"]) == {"a": {"vistas": 9, "likes": 2, "compartidos": 4}, "b": {"vistas": 1, "likes": None, "compartidos": None}}


def test_instagram_un_video_borrado_no_tapa_los_demas(monkeypatch):
    bien = R({"data": [{"name": n, "values": [{"value": v}]} for n, v in (("views", 8), ("likes", 2), ("shares", 1))]})
    guiado(monkeypatch, instagram, ErrorRed("borrado", 400), bien)
    assert instagram.numeros(["x", "y"]) == {"y": {"vistas": 8, "likes": 2, "compartidos": 1}}
    guiado(monkeypatch, instagram, ErrorRed("sin permiso", 400))
    with pytest.raises(ErrorRed):
        instagram.numeros(["x"])


def test_buffer_lee_varios_videos_en_una_peticion(buffer):  # noqa: F811
    m = [{"type": "views", "value": 30.0}, {"type": "reactions", "value": 4.0}, {"type": "shares", "value": 0.0}]
    l = buffer(g(p0={"metrics": m}, p1={"metrics": [{"type": "views", "value": 0}]}))
    assert tiktok.numeros(["a", "b"]) == {"a": {"vistas": 30, "likes": 4, "compartidos": 0}}
    assert len(l) == 1 and l[0][2]["json"]["variables"] == {"i0": "a", "i1": "b"} and json.dumps(l[0][2]["json"])


def test_buffer_una_publicacion_borrada_no_tapa_las_demas(buffer):  # noqa: F811
    buffer(R({"errors": [{"message": "no existe"}]}), R({"errors": [{"message": "no existe"}]}), g(p0={"metrics": [{"type": "views", "value": 3}]}))
    assert list(tiktok.numeros(["a", "b"])) == ["b"]


def test_buffer_con_la_clave_vencida_lo_dice(buffer):  # noqa: F811
    buffer(*[R({"errors": [{"message": "clave vencida"}]})] * 3)
    with pytest.raises(ErrorRed, match="clave vencida"):
        tiktok.numeros(["a", "b"])
