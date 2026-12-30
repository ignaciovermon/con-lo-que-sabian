import numpy as np
import pytest

from clqs import voz

HZ = 24000


def tono(segundos):
    return (np.sin(np.arange(int(segundos * HZ)) / 20) * .3).astype("float32")


@pytest.fixture
def molde(proyecto, monkeypatch):
    monkeypatch.setitem(voz.CONFIG, "ritmo_molde", 1)
    (proyecto / "marca").mkdir()
    (proyecto / "marca/voz.wav").write_bytes(b"x")
    (proyecto / "marca/voz.txt").write_text("Hola", encoding="utf-8")
    return proyecto


@pytest.fixture
def kokoro(monkeypatch):
    monkeypatch.setattr(voz, "decir", lambda t: (tono(1), HZ))


def test_sin_molde_se_usa_la_voz_de_siempre(proyecto, kokoro, monkeypatch):
    monkeypatch.setattr(voz, "decir_molde", lambda *a: pytest.fail("no toca"))
    assert len(voz.narrar(["uno", "dos"])[2]) == 2


def test_con_molde_narra_la_voz_nueva(molde, monkeypatch):
    monkeypatch.setattr(voz, "decir", lambda t: pytest.fail("no toca"))
    monkeypatch.setattr(voz, "decir_molde", lambda t, n: (tono(len(t) / 14), HZ))
    _, hz, tiempos = voz.narrar(["Una frase corta de prueba.", "Otra frase corta de prueba."])
    assert hz == HZ and tiempos[1][0] == pytest.approx(tiempos[0][2])


def test_una_frase_que_se_alarga_o_se_corta_se_repite(molde, monkeypatch):
    frase, largos, vistos = "Una frase corta de prueba.", [12, .2, 1.8], []

    def decir(t, n):
        vistos.append(n)
        return tono(largos[n]), HZ
    monkeypatch.setattr(voz, "decir_molde", decir)
    assert voz.narrar([frase])[2][0][1] == pytest.approx(1.8, abs=.05) and vistos == [0, 1, 2]


def test_la_pregunta_final_se_dice_rapido_y_vale_a_la_primera(molde, monkeypatch):
    vistos = []
    monkeypatch.setattr(voz, "decir_molde", lambda t, n: (vistos.append(n), (tono(.85), HZ))[1])
    voz.narrar(["¿Qué habrías hecho tú?"])
    assert vistos == [0]


def test_si_la_voz_nueva_falla_todo_el_video_usa_la_de_siempre(molde, kokoro, monkeypatch):
    def decir(t, n):
        if t == "dos":
            raise RuntimeError("sin memoria")
        return tono(.3), HZ
    monkeypatch.setattr(voz, "decir_molde", decir)
    assert [round(d, 1) for _, d, _ in voz.narrar(["uno", "dos"])[2]] == [1.0, 1.0]


def test_el_ritmo_acelera_sin_cambiar_el_tono(molde, monkeypatch):
    monkeypatch.setitem(voz.CONFIG, "ritmo_molde", 1.25)
    monkeypatch.setattr(voz, "decir_molde", lambda t, n: (tono(2), HZ))
    a, _, tiempos = voz.narrar(["Una frase corta de prueba."])
    assert tiempos[0][1] == pytest.approx(1.6, abs=.06)
    cruces = lambda x: np.sum(np.diff(np.sign(x)) != 0) / len(x)  # noqa: E731
    assert cruces(a[4000:30000]) == pytest.approx(cruces(tono(2)), rel=.05)
