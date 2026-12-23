import pytest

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
    (msg("/imagen 7 Moscow 1983", FICHA), {"accion": "imagen", "id": "petrov-1983", "n": 7, "consulta": "Moscow 1983"}),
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
