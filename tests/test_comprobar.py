from clqs import __main__ as m
from clqs import guion, red, telegram
from clqs.redes import instagram, youtube


def test_gemini_va_al_final_y_su_caida_no_tapa_lo_demas(monkeypatch, capsys):
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setattr(telegram, "enviar", lambda *a, **k: None)
    monkeypatch.setattr(youtube, "comprobar", lambda: "canal")
    monkeypatch.setattr(instagram, "comprobar", lambda: "cuenta")
    visto = {}

    def caido(metodo, url, intentos=4, timeout=60, espera=3, **kw):
        visto.update(salida=capsys.readouterr().out, maximo=intentos * (timeout + 120))
        raise red.ErrorRed("503 alta demanda")

    monkeypatch.setattr(guion, "pedir", caido)
    assert m.comprobar() == 1
    for nombre in ("Telegram", "YouTube", "Instagram"):
        assert f"BIEN   {nombre}" in visto["salida"]
    assert visto["maximo"] <= 480  # cabe en los 10 minutos de la tarea
    assert "FALLA  Gemini" in capsys.readouterr().out
