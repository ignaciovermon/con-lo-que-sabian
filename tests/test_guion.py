import pytest

from clqs import datos, guion
from clqs.validar import validar


@pytest.mark.parametrize("id_", sorted(p.stem for p in (datos.RAIZ / "datos/episodios").glob("*.json")))
def test_cada_guion_escrito_cumple_las_reglas(id_):
    ep = datos.episodio(id_)
    assert ep["id"] == id_ and validar(ep, datos.fichas()[id_])[0] == []


def test_catalogo_dice_que_se_puede_dibujar(ficha):
    c = guion.catalogo(ficha)
    assert "isla_helada" in c and "naufragos (grupo de" in c and "ventisca" in c


def test_las_aperturas_se_pueden_decir_con_pocos_votos():
    for ruta in (datos.RAIZ / "datos/episodios").glob("*.json"):
        ep = datos.episodio(ruta.stem)
        assert all(ep[p]["aperturas"]["porcentaje"].startswith("El {{pct}} ") for p in ("parte_2_real", "parte_2_alternativa")), ruta.stem
        assert ep["parte_2_real"]["aperturas"]["pocos_votos"].startswith("Con {{votos_total}} votos,"), ruta.stem
