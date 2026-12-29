"""Cuenta votos A/B en comentarios. Solo biblioteca estándar.

comentarios: lista de (red, id_de_autor, fecha_iso, texto). Cada persona vota una vez por red: vale su último voto claro.
"""
import re
import unicodedata
from collections import Counter

MINIMO = 10  # con menos votos gana igual el más votado, pero no se dice el porcentaje: «el 100 %» de una persona engaña
LETRA = r"[\"'«(\[*]*([ab])[\"'»)\]*]*"
# «A» sola, repetida o seguida de puntuación, símbolo o motivo: «A», «AAA», «B!!», «b porque...», «A) ...»
SOLA = re.compile(rf"^\W*{LETRA}\1*(?=\s*$|\s*[^\w\s]|\s+(?:porque|pq|xq|por|sin duda|siempre|obvio|claro|definitivamente|100)\b)")
# «opción A», «la B», «voto por A», «elijo B», «team A»
NOMBRADA = re.compile(rf"\b(?:opci[oó]n|letra|la|voto|votar[ií]a|por|elijo|elegir[ií]a|team|equipo|digo|ser[ií]a)\s+{LETRA}(?!\w)(?!\s+(?:m[ií]|la|los|las|el|un|una|su|sus|veces|ver|que|vapor)\b)")


def voto(texto):
    t = texto.replace("🅰", "a").replace("🅱", "b").replace("\ufe0f", "")
    t = unicodedata.normalize("NFKC", t).strip().lower()
    letras = {m.group(1) for m in NOMBRADA.finditer(t)}
    if m := SOLA.match(t):
        letras.add(m.group(1))
    return letras.pop().upper() if len(letras) == 1 else None  # sin voto, o menciona las dos


def contar(comentarios):
    ultimo = {}
    for red, autor, _, texto in sorted(comentarios, key=lambda c: c[2]):
        if v := voto(texto):
            ultimo[red, autor] = v
    return Counter(ultimo.values())


def elegir_rama(votos, opcion_real):
    """Devuelve (parte, apertura, porcentaje de la opción que se cuenta o None)."""
    a, b = votos["A"], votos["B"]
    total = a + b
    if not total:
        return "parte_2_real", "pocos_votos", None
    if a == b:
        return "parte_2_real", "empate", 50
    ganadora = "A" if a > b else "B"
    parte = "parte_2_real" if ganadora == opcion_real else "parte_2_alternativa"
    if total < MINIMO:
        return parte, "mayoria", None
    return parte, "porcentaje", round(100 * max(a, b) / total)
