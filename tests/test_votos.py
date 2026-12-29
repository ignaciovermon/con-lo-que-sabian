from collections import Counter

import pytest

from clqs.votos import contar, elegir_rama, voto


@pytest.mark.parametrize("texto,letra", [
    ("A", "A"), ("b!!", "B"), ("AAA", "A"), ("🅰️", "A"), ("Opción B, sin duda", "B"), ("B porque sí", "B"),
    ("a mí me gustó", None), ("A o B, no sé", None), ("Buenísimo", None), ("voto por la A", "A"),
])
def test_voto(texto, letra):
    assert voto(texto) == letra


def test_vale_el_ultimo_voto_de_cada_persona_por_red():
    c = contar([("yt", "ana", "2026-01-02", "B"), ("yt", "ana", "2026-01-01", "A"), ("ig", "ana", "2026-01-01", "A")])
    assert c == Counter(A=1, B=1)


@pytest.mark.parametrize("a,b,esperado", [
    (7, 3, ("parte_2_alternativa", "porcentaje", 70)), (5, 5, ("parte_2_real", "empate", 50)),
    (3, 1, ("parte_2_alternativa", "mayoria", None)), (0, 1, ("parte_2_real", "mayoria", None)),  # con pocos votos también gana el más votado
    (0, 0, ("parte_2_real", "pocos_votos", None)), (1, 1, ("parte_2_real", "empate", 50)), (4, 16, ("parte_2_real", "porcentaje", 80)),
])
def test_rama(a, b, esperado):
    assert elegir_rama(Counter(A=a, B=b), "B") == esperado
