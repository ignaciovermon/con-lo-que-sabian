import json

import pytest

from clqs.red import ErrorRed
from clqs.redes import PublicacionDudosa, buffer as modulo_buffer, facebook, instagram, tiktok, youtube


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


RECHAZO = ErrorRed('POST rupload: 400 {"debug_info":{"type":"ProcessingFailedError"}}', 400)


def test_instagram_publica_si_termina_de_procesar_despues_del_rechazo(monkeypatch, video):
    guiado(monkeypatch, instagram, R({"id": "c", "uri": "u"}), RECHAZO, R({"status_code": "IN_PROGRESS"}), R({"status_code": "FINISHED"}), R({"id": "m"}))
    assert instagram.subir(video, "", "t", []) == "m"


def test_instagram_busca_el_video_en_una_direccion_si_rechaza_la_subida(monkeypatch, video):
    monkeypatch.setenv("BUFFER_API_KEY", "x")
    monkeypatch.setattr(modulo_buffer, "direccion", lambda v: "https://buffer/v.mp4")
    l = guiado(monkeypatch, instagram, R({"id": "c", "uri": "u"}), RECHAZO, R({"status_code": "ERROR"}),
               R({"id": "c2"}), R({"status_code": "FINISHED"}), R({"id": "m"}))
    assert instagram.subir(video, "", "texto", []) == "m"
    assert l[3][2]["data"] == {"media_type": "REELS", "caption": "texto", "video_url": "https://buffer/v.mp4"}
    assert l[-1][2]["data"] == {"creation_id": "c2"}


def test_instagram_sin_otra_via_informa_el_rechazo(monkeypatch, video):
    monkeypatch.delenv("BUFFER_API_KEY", raising=False)
    guiado(monkeypatch, instagram, R({"id": "c", "uri": "u"}), RECHAZO, R({"status_code": "ERROR"}))
    with pytest.raises(ErrorRed, match="ProcessingFailedError"):
        instagram.subir(video, "", "t", [])


def test_instagram_otros_errores_de_subida_no_cambian_de_via(monkeypatch, video):
    l = guiado(monkeypatch, instagram, R({"id": "c", "uri": "u"}), ErrorRed("clave vencida", 401))
    with pytest.raises(ErrorRed, match="vencida"):
        instagram.subir(video, "", "t", [])
    assert len(l) == 2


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


# ---------- TikTok, por medio de Buffer ----------

def g(**data):
    return R({"data": data})


CUENTA = g(account={"organizations": [{"id": "org"}]})
CANALES = g(channels=[{"id": "ig", "name": "otra", "displayName": None, "service": "instagram"},
                      {"id": "tt", "name": "ysichile", "displayName": "¿Y si?", "service": "tiktok"}])
ARCHIVO = R({"id": "vid", "status": "ready"}, 201)
CREADO = g(createPost={"__typename": "PostActionSuccess", "post": {"id": "p1"}})


def estado_post(estado, error=None):
    return g(post={"status": estado, "error": error and {"message": error}})


@pytest.fixture
def buffer(monkeypatch):
    monkeypatch.setenv("BUFFER_API_KEY", "SECRETA")
    monkeypatch.setattr(modulo_buffer.time, "sleep", lambda s: None)
    return lambda *r: guiado(monkeypatch, modulo_buffer, *r)


def test_tiktok_sube_el_archivo_y_espera_la_confirmacion(buffer, video):
    l = buffer(CUENTA, CANALES, ARCHIVO, CREADO, estado_post("sending"), estado_post("sent"))
    assert tiktok.subir(video, "Título", "texto", []) == "p1"
    archivo, crear = l[2][2], l[3][2]
    assert archivo["data"] == b"123456" and archivo["headers"]["Upload-Length"] == "6"
    e = crear["json"]["variables"]["input"]
    assert e["channelId"] == "tt" and e["assets"] == [{"video": {"id": "vid"}}] and e["text"] == "Título\n\ntexto"
    assert e["mode"] == "shareNow" and e["schedulingType"] == "automatic" and e["metadata"]["tiktok"]["isAiGenerated"] is True
    assert crear["intentos"] == 1  # crear no se repite, para no duplicar


def test_tiktok_espera_a_que_el_archivo_este_listo(buffer, video):
    l = buffer(CUENTA, CANALES, R({"id": "vid", "status": "processing"}, 201),
               g(assets={"edges": [{"node": {"id": "vid", "status": "ready"}}]}), CREADO, estado_post("sent"))
    assert tiktok.subir(video, "t", "d", []) == "p1" and len(l) == 6


def test_tiktok_rechazo_claro_se_puede_reintentar(buffer, video):
    buffer(CUENTA, CANALES, ARCHIVO, g(createPost={"__typename": "InvalidInputError", "message": "texto largo"}))
    with pytest.raises(ErrorRed, match="texto largo"):
        tiktok.subir(video, "t", "d", [])
    buffer(CUENTA, CANALES, ARCHIVO, CREADO, estado_post("error", "cuenta desconectada"))
    with pytest.raises(ErrorRed, match="cuenta desconectada"):
        tiktok.subir(video, "t", "d", [])


@pytest.mark.parametrize("final", [[ErrorRed("corte")], [ErrorRed("caído", 502)], [CREADO] + [estado_post("sending")] * 60, [CREADO, ErrorRed("corte")]])
def test_tiktok_sin_confirmacion_queda_dudoso(buffer, video, final):
    buffer(CUENTA, CANALES, ARCHIVO, *final)
    with pytest.raises(PublicacionDudosa):
        tiktok.subir(video, "t", "d", [])


def test_tiktok_no_publica_en_una_cuenta_ajena(buffer, video):
    ajena = {"id": "z", "name": "otra", "displayName": "Otra", "service": "tiktok"}
    for canales in ([ajena], []):
        l = buffer(CUENTA, g(channels=canales))
        with pytest.raises(ErrorRed, match="ysichile"):
            tiktok.subir(video, "t", "d", [])
        assert len(l) == 2


def test_buffer_da_la_direccion_del_archivo_subido(buffer, video):
    buffer(CUENTA, ARCHIVO, g(assets={"edges": [{"node": {"source": "https://buffer/v.mp4"}}]}))
    assert modulo_buffer.direccion(video) == "https://buffer/v.mp4"


def test_tiktok_error_de_la_consulta(buffer):
    buffer(R({"errors": [{"message": "clave vencida"}]}))
    with pytest.raises(ErrorRed, match="clave vencida"):
        tiktok.comprobar()


def test_tiktok_comprobar_dice_la_cuenta(buffer):
    buffer(CUENTA, CANALES)
    assert tiktok.comprobar() == "cuenta ysichile, por Buffer"


def test_facebook_publica_un_reel_solo_en_la_pagina_del_canal(buffer, video):
    pagina = {"id": "fb", "name": "¿Y si? Chile", "displayName": None, "service": "facebook"}
    otra = {"id": "z", "name": "Otro negocio", "displayName": "Otro negocio", "service": "facebook"}
    l = buffer(CUENTA, g(channels=[otra, pagina]), ARCHIVO, CREADO, estado_post("sent"))
    assert facebook.subir(video, "Título", "texto", []) == "p1"
    e = l[3][2]["json"]["variables"]["input"]
    assert e["channelId"] == "fb" and e["metadata"] == {"facebook": {"type": "reel"}}
    l = buffer(CUENTA, g(channels=[otra]))
    with pytest.raises(ErrorRed, match="Facebook"):
        facebook.subir(video, "t", "d", [])
    assert len(l) == 2


def test_instagram_cuenta_los_comentarios_que_dice_tener(monkeypatch):
    guiado(monkeypatch, instagram, R({"comments_count": 7}))
    assert instagram.total_comentarios("m") == 7
