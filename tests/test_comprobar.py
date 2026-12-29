from clqs import __main__ as m
from clqs import telegram
from clqs.redes import instagram, youtube


def test_una_clave_caida_no_tapa_las_demas(monkeypatch, capsys):
    monkeypatch.setattr(telegram, "enviar", lambda *a, **k: None)
    monkeypatch.setattr(instagram, "comprobar", lambda: "cuenta")

    def caido():
        raise RuntimeError("503")
    monkeypatch.setattr(youtube, "comprobar", caido)
    assert m.comprobar() == 1
    salida = capsys.readouterr().out
    assert "FALLA  YouTube" in salida and "BIEN   Telegram" in salida and "BIEN   Instagram" in salida and "Gemini" not in salida
