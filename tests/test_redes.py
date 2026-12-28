import json

import pytest

from clqs.red import ErrorRed
from clqs.redes import PublicacionDudosa, instagram, youtube


class R:
    def __init__(self, cuerpo=None, codigo=200, cab=None):
        self.cuerpo, self.status_code, self.headers = cuerpo or {}, codigo, cab or {}

    def json(self):
        return self.cuerpo


@pytest.fixture(autouse=True)
def claves(monkeypatch):
    for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN", "INSTAGRAM_TOKEN", "INSTAGRAM_USER_ID"):
        monkeypatch.setenv(k, "x")
    monkeypatch.setattr(youtube, "token", lambda: "T")
    monkeypatch.setattr(instagram.time, "sleep", lambda s: None)


def guiado(monkeypatch, modulo, *respuestas):
    llamadas, cola = [], list(respuestas)

    def pedir(metodo, url, **k):
        llamadas.append((metodo, url, k))
        r = cola.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(modulo, "pedir", pedir)
    return llamadas


@pytest.fixture
def video(tmp_path):
    (tmp_path / "v.mp4").write_bytes(b"123456")
    return tmp_path / "v.mp4"


def test_youtube_sube_y_devuelve_el_id(monkeypatch, video):
    l = guiado(monkeypatch, youtube, R(cab={"Location": "http://sesion"}), R({"id": "abc"}, 201))
    assert youtube.subir(video, "T" * 150, "d", ["x"]) == "abc"
    cuerpo = l[0][2]["json"]
    assert len(cuerpo["snippet"]["title"]) <= 100 and cuerpo["status"]["selfDeclaredMadeForKids"] is False
    assert l[1][1] == "http://sesion"


def test_youtube_corte_al_final_consulta_la_sesion_antes_de_rendirse(monkeypatch, video):
    guiado(monkeypatch, youtube, R(cab={"Location": "http://s"}), ErrorRed("corte"), R({"id": "abc"}, 201))
    assert youtube.subir(video, "t", "d", []) == "abc"


def test_youtube_reanuda_desde_el_byte_recibido(monkeypatch, video):
    l = guiado(monkeypatch, youtube, R(cab={"Location": "http://s"}), ErrorRed("corte"), R({}, 308, {"Range": "bytes=0-2"}), R({"id": "z"}, 201))
    assert youtube.subir(video, "t", "d", []) == "z"
    assert l[3][2]["data"] == b"456" and l[3][2]["headers"]["Content-Range"] == "bytes 3-5/6"


def test_youtube_sin_respuesta_queda_dudoso(monkeypatch, video):
    guiado(monkeypatch, youtube, R(cab={"Location": "http://s"}), *[ErrorRed("corte")] * 20)
    with pytest.raises(PublicacionDudosa):
        youtube.subir(video, "t", "d", [])


def test_youtube_comentarios_recorre_las_paginas(monkeypatch):
    def hilo(autor):
        return {"snippet": {"topLevelComment": {"snippet": {
            "authorChannelId": {"value": autor}, "publishedAt": "2026-01-01T00:00:00Z", "textOriginal": "A"}}}}
    guiado(monkeypatch, youtube, R({"items": [hilo("1")], "nextPageToken": "p"}), R({"items": [hilo("2")]}))
    assert youtube.comentarios("v") == [("youtube", "1", "2026-01-01T00:00:00Z", "A"), ("youtube", "2", "2026-01-01T00:00:00Z", "A")]


def test_instagram_sube_espera_y_publica(monkeypatch, video):
    l = guiado(monkeypatch, instagram, R({"id": "c", "uri": "https://rupload.facebook.com/x"}), R({"success": True}),
               R({"status_code": "IN_PROGRESS"}), R({"status_code": "FINISHED"}), R({"id": "m"}))
    assert instagram.subir(video, "", "texto", []) == "m"
    assert l[-1][1].endswith("/media_publish") and l[-1][2]["intentos"] == 1
    assert "x" not in json.dumps(l[-1][2].get("params", {}))  # la clave va en la cabecera, no en la dirección


def test_instagram_error_de_proceso_no_publica(monkeypatch, video):
    l = guiado(monkeypatch, instagram, R({"id": "c", "uri": "u"}), R(), R({"status_code": "ERROR", "status": "formato"}))
    with pytest.raises(ErrorRed):
        instagram.subir(video, "", "t", [])
    assert not any("media_publish" in x[1] for x in l)


def test_instagram_corte_al_publicar_es_dudoso(monkeypatch, video):
    guiado(monkeypatch, instagram, R({"id": "c", "uri": "u"}), R(), R({"status_code": "FINISHED"}), ErrorRed("corte"))
    with pytest.raises(PublicacionDudosa):
        instagram.subir(video, "", "t", [])


def test_instagram_rechazo_claro_al_publicar_se_puede_reintentar(monkeypatch, video):
    guiado(monkeypatch, instagram, R({"id": "c", "uri": "u"}), R(), R({"status_code": "FINISHED"}), ErrorRed("no", 400))
    with pytest.raises(ErrorRed):
        instagram.subir(video, "", "t", [])


def test_instagram_dice_de_quien_es_la_clave_cuando_no_llega_a_la_cuenta(monkeypatch):
    guiado(monkeypatch, instagram, ErrorRed("no existe", 400), R({"name": "Mi página", "instagram_business_account": {"username": "mia"}}))
    with pytest.raises(ErrorRed, match="Mi página.*@mia.*INSTAGRAM_USER_ID"):
        instagram.comprobar()
    guiado(monkeypatch, instagram, ErrorRed("no existe", 400), ErrorRed("campo", 400), R({"name": "Ana"}))
    with pytest.raises(ErrorRed, match="Ana.*no de una página"):
        instagram.comprobar()
    guiado(monkeypatch, instagram, ErrorRed("no existe", 400), R({"name": "Mi página"}))
    with pytest.raises(ErrorRed, match="Mi página.*sin Instagram"):
        instagram.comprobar()
