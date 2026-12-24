import json

import pytest

from clqs import guion


def test_acepta_un_guion_valido_a_la_primera(ep, ficha):
    pedidos = []

    def gemini(p):
        pedidos.append(p)
        return "```json\n" + json.dumps(ep) + "\n```"
    assert guion.escribir(ficha, llamar=gemini) == ep
    assert len(pedidos) == 1 and "{{FICHA}}" not in pedidos[0] and "Luis Pardo" in pedidos[0]


def test_devuelve_los_errores_al_modelo_y_reintenta(ep, ficha):
    malo = json.loads(json.dumps(ep))
    malo["parte_1"]["escenas"][0]["hechos"] = ["h99"]
    salidas, pedidos = [json.dumps(malo), json.dumps(ep)], []

    def gemini(p):
        pedidos.append(p)
        return salidas.pop(0)
    assert guion.escribir(ficha, llamar=gemini) == ep
    assert "h99" in pedidos[1].split("Corrige estos errores")[1]


@pytest.mark.parametrize("basura", ["no es json", "[]", '{"parte_1": {}}', '{"parte_1": {"escenas": []}}', "null"])
def test_nunca_deja_pasar_basura(basura, ficha):
    with pytest.raises(guion.GuionInvalido):
        guion.escribir(ficha, llamar=lambda p: basura)


def test_no_acepta_un_episodio_de_otra_ficha(ep, ficha):
    ep["id"] = "otro-suceso"
    with pytest.raises(guion.GuionInvalido):
        guion.escribir(ficha, llamar=lambda p: json.dumps(ep))


def test_el_comentario_de_revision_llega_al_modelo(ep, ficha):
    pedidos = []
    guion.escribir(ficha, "menos cifras", ep, lambda p: pedidos.append(p) or json.dumps(ep))
    assert "menos cifras" in pedidos[0]


def test_lee_el_texto_de_la_respuesta_de_gemini():
    r = {"status": "completed", "steps": [{"type": "thought", "content": [{"type": "text", "text": "no"}]},
                                          {"type": "model_output", "content": [{"type": "text", "text": "{}"}]}]}
    assert guion.texto_de(r) == "{}"
    with pytest.raises(guion.GuionInvalido):
        guion.texto_de({"status": "failed", "steps": []})


def test_el_modelo_recibe_solo_lo_que_se_puede_dibujar(ep, ficha):
    pedidos = []
    guion.escribir(ficha, llamar=lambda p: pedidos.append(p) or json.dumps(ep))
    p = pedidos[0]
    assert "{{" not in p.replace("{{pct}}", "").replace("{{votos_total}}", "")
    assert "puerto: personajes, vapor" in p and "tiembla" in p and "ventisca" in p and "acercar" in p
    assert "perforadora" not in p


def test_un_futuro_lleva_sus_propias_reglas(ep, ficha):
    pedidos, normal = [], []
    with pytest.raises(guion.GuionInvalido):
        guion.escribir({**ficha, "tipo": "futuro"}, llamar=lambda p: pedidos.append(p) or json.dumps(ep))
    assert "Si eligiéramos B" in pedidos[0]
    guion.escribir(ficha, llamar=lambda p: normal.append(p) or json.dumps(ep))
    assert "Si eligiéramos" not in normal[0]


def test_la_correccion_explica_como_se_numeran_las_escenas(ep, ficha):
    pedidos = []
    guion.escribir(ficha, "en la escena 14 pon el mapa", ep, lambda p: pedidos.append(p) or json.dumps(ep))
    assert f"parte_2_real, de la {len(ep['parte_1']['escenas']) + 1} a la" in pedidos[0]
