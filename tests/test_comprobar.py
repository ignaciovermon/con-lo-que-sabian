from clqs import __main__ as m
from clqs import telegram
from clqs.redes import facebook, instagram, tiktok, youtube


def test_una_clave_caida_no_tapa_las_demas(monkeypatch, capsys):
    monkeypatch.delenv("BUFFER_API_KEY", raising=False)
    monkeypatch.setattr(m.flujo, "votos_abiertos", lambda s: ["yelcho, instagram: 3"])
    monkeypatch.setattr(m.reporte, "armar", lambda *a: (["YOUTUBE"], {}))
    monkeypatch.setattr(telegram, "enviar", lambda *a, **k: None)
    monkeypatch.setattr(instagram, "comprobar", lambda: "cuenta")

    def caido():
        raise RuntimeError("503")
    monkeypatch.setattr(youtube, "comprobar", caido)
    assert m.comprobar() == 1
    salida = capsys.readouterr().out
    assert "FALLA  YouTube" in salida and "BIEN   Telegram" in salida and "BIEN   Instagram" in salida and "SALTA  TikTok" in salida and "yelcho, instagram: 3" in salida


def test_tiktok_se_comprueba_si_esta_la_clave(monkeypatch, capsys):
    monkeypatch.setenv("BUFFER_API_KEY", "x")
    monkeypatch.setattr(telegram, "enviar", lambda *a, **k: None)
    monkeypatch.setattr(m.flujo, "votos_abiertos", lambda s: [])
    monkeypatch.setattr(m.reporte, "armar", lambda *a: (["YOUTUBE"], {}))
    for red in (youtube, instagram, tiktok, facebook):
        monkeypatch.setattr(red, "comprobar", lambda: "cuenta")
    assert m.comprobar() == 0 
    salida = capsys.readouterr().out
    assert "BIEN   TikTok" in salida and "BIEN   Facebook" in salida
