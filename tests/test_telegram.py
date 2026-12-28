import json

import pytest

from clqs import telegram
from clqs.telegram import interpretar, trozos

YO = 42


def msg(texto, responde=None, chat=YO):
    m = {"text": texto, "chat": {"id": chat}, "from": {"id": chat}}
    if responde:
        m["reply_to_message"] = {"text": responde}
    return {"update_id": 1, "message": m}


def boton(dato, chat=YO):
    return {"update_id": 1, "callback_query": {"id": "9", "data": dato, "from": {"id": chat}, "message": {"chat": {"id": chat}}}}


FICHA = "Guion para revisar\nID: petrov-1983 · v2"


@pytest.mark.parametrize("u,esperado", [
    (boton("ok:petrov-1983:2"), {"accion": "aprobar", "id": "petrov-1983", "version": 2}),
    (boton("no:petrov-1983:2"), {"accion": "descartar", "id": "petrov-1983", "version": 2}),
    (msg("menos cifras", FICHA), {"accion": "corregir", "id": "petrov-1983", "texto": "menos cifras"}),
    (msg("/imagen 7 Moscow 1983", FICHA), {"accion": "ayuda"}),
    (msg("/tiktok 12 8"), {"accion": "tiktok", "A": 12, "B": 8}),
    (msg("/estado"), {"accion": "estado"}),
    (msg("hola"), {"accion": "ayuda"}),
    (msg("/imagen siete x", FICHA), {"accion": "ayuda"}),
])
def test_ordenes(u, esperado):
    assert interpretar(u, YO) == esperado


@pytest.mark.parametrize("u", [msg("/tiktok 1 2", chat=7), boton("ok:petrov-1983:2", chat=7), {"update_id": 1}, boton("raro")])
def test_ignora_a_desconocidos_y_datos_raros(u):
    assert interpretar(u, YO) is None


def test_un_grupo_no_puede_suplantar_a_la_persona():
    u = msg("/tiktok 1 2")
    u["message"]["from"]["id"] = 7
    assert interpretar(u, YO) is None


def test_trozos_respeta_el_limite_sin_perder_lineas():
    t = "\n".join(f"línea {i} " + "x" * 90 for i in range(100))
    p = trozos(t)
    assert all(len(x) <= 4000 for x in p) and "\n".join(p) == t


@pytest.mark.parametrize("texto, accion", [("Aprobar", "aprobar"), ("aprobar guion", "aprobar"), ("Apruebo.", "aprobar"), ("descartar", "descartar")])
def test_aprobar_tambien_se_puede_escribir(texto, accion):
    assert interpretar(msg(texto), YO) == {"accion": accion, "id": None, "version": None}
    assert interpretar(msg(texto, "¿Apruebas?\nID: yelcho-1916 · v2"), YO) == {"accion": accion, "id": "yelcho-1916", "version": 2}


def test_aprobar_con_mas_texto_sigue_siendo_una_correccion():
    assert interpretar(msg("aprobar pero más corto", "ID: yelcho-1916 · v2"), YO)["accion"] == "corregir"


def test_foto_del_bot_va_como_archivo_adjunto(tmp_path, monkeypatch):
    (tmp_path / "f.jpg").write_bytes(b"x")
    visto = {}
    monkeypatch.setattr(telegram, "_api", lambda metodo, archivos=None, **d: visto.update(metodo=metodo, archivos=archivos, **d))
    telegram.poner_foto(tmp_path / "f.jpg")
    assert visto["metodo"] == "setMyProfilePhoto" and "foto" in visto["archivos"]
    assert json.loads(visto["photo"]) == {"type": "static", "photo": "attach://foto"}


@pytest.mark.parametrize("texto, esperado", [
    ("/temas", {"accion": "temas"}),
    ("/tema Rancagua", {"accion": "tema", "texto": "Rancagua"}),
    ("/tema@ysichile_bot  los 33 ", {"accion": "tema", "texto": "los 33"}),
    ("/tema", {"accion": "temas"}),
    ("/idea El terremoto de Valdivia\nde 1960", {"accion": "idea", "texto": "El terremoto de Valdivia de 1960"}),
    ("/idea", {"accion": "ayuda"}),
])
def test_ordenes_de_temas(texto, esperado):
    assert interpretar(msg(texto), YO) == esperado


def test_el_menu_del_bot_solo_ofrece_ordenes_que_entiende(monkeypatch):
    visto = {}
    monkeypatch.setattr(telegram, "_api", lambda metodo, archivos=None, **d: visto.update(metodo=metodo, **d))
    telegram.poner_menu()
    ordenes = [c["command"] for c in json.loads(visto["commands"])]
    assert visto["metodo"] == "setMyCommands" and {"temas", "tema", "idea", "estado"} <= set(ordenes)
    assert all(interpretar(msg(f"/{o} 1 2"), YO)["accion"] != "ayuda" for o in ordenes)
