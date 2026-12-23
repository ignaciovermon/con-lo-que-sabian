import pytest
import requests

from clqs import red


class R:
    def __init__(self, codigo, texto="", cab=None):
        self.status_code, self.text, self.headers = codigo, texto, cab or {}


@pytest.fixture
def servidor(monkeypatch):
    esperas = []
    monkeypatch.setattr(red.time, "sleep", esperas.append)

    def poner(*respuestas):
        cola = list(respuestas)

        def falso(*a, **k):
            r = cola.pop(0)
            if isinstance(r, Exception):
                raise r
            return r
        monkeypatch.setattr(red.requests, "request", falso)
        return cola
    return poner, esperas


def test_reintenta_cuota_agotada_y_respeta_la_espera_pedida(servidor):
    poner, esperas = servidor
    poner(R(429, cab={"Retry-After": "7"}), requests.ConnectionError("corte"), R(200))
    assert red.pedir("GET", "http://x").status_code == 200
    assert esperas[0] == 7 and len(esperas) == 2


def test_un_error_definitivo_no_se_reintenta(servidor):
    poner, _ = servidor
    cola = poner(R(400, "mal"), R(200))
    with pytest.raises(red.ErrorRed) as e:
        red.pedir("GET", "http://x")
    assert e.value.codigo == 400 and len(cola) == 1


def test_los_registros_no_muestran_claves(servidor):
    poner, _ = servidor
    poner(R(401, "access_token=SECRETO"))
    with pytest.raises(red.ErrorRed) as e:
        red.pedir("GET", "https://api.telegram.org/bot123:SECRETO/getMe?key=SECRETO")
    assert "SECRETO" not in str(e.value)


def test_se_identifica_con_el_contacto_configurado(monkeypatch):
    monkeypatch.setenv("CONTACTO", "canal@example.org")
    assert red.agente() == "clqs-bot/1.0 (canal@example.org)"
    monkeypatch.setenv("CONTACTO", "")
    assert red.agente() == "clqs-bot/1.0"
