"""Reporte diario por Telegram: seguidores de cada red, y vistas, likes y compartidos de cada video.

Cada red ofrece `seguidores()` y `numeros(ids)`, que devuelve {id: {vistas, likes, compartidos}}. Un dato que la red
no entrega queda en None y se dice así: nunca se muestra como cero.
"""
import logging

from . import datos, turno
from .red import limpiar

log = logging.getLogger("clqs")
DIAS = 30  # Buffer deja de actualizar los números a los 30 días
CAMPOS = ("vistas", "likes", "compartidos")
UNO = {"vistas": "vista", "likes": "like", "compartidos": "compartido", "suscriptores": "suscriptor", "seguidores": "seguidor"}
NOMBRES = {"youtube": "YOUTUBE", "instagram": "INSTAGRAM", "tiktok": "TIKTOK", "facebook": "FACEBOOK"}
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def _cuenta(n, campo):
    if n is None:
        return f"{campo} sin dato"
    return f"{n} {UNO[campo] if n == 1 else campo}"


def _seguidores(red, n, antes):
    que = "suscriptores" if red == "youtube" else "seguidores"
    if n is None:
        return f"{que}: la red no me da este dato"
    return _cuenta(n, que) + ("" if antes is None else f" ({n - antes:+d})" if n != antes else " (igual)")


def _sumar(filas):
    r = {}
    for c in CAMPOS:
        valores = [f[c] for f in filas if f.get(c) is not None]
        r[c] = sum(valores) if valores else None
    return r


def _seccion(red, modulo, piezas, antes):
    """Devuelve (líneas, resumen para comparar mañana)."""
    try:
        seguidores = modulo.seguidores()
    except Exception as e:
        log.warning("%s, seguidores: %s", red, limpiar(repr(e))[:300])
        seguidores = None
    lineas = [f"{NOMBRES[red]} · {_seguidores(red, seguidores, antes.get('seguidores'))}"]
    if not piezas:
        return lineas + ["Todavía no hay videos aquí."], {"seguidores": seguidores}
    try:
        numeros = modulo.numeros([i for i, _ in piezas])
    except Exception as e:
        return lineas + [f"No pude leer los videos: {limpiar(repr(e))[:300]}"], {"seguidores": seguidores}
    total = _sumar(numeros.values())
    if len(numeros) > 1:
        lineas.append("Total: " + ", ".join(_cuenta(total[c], c) for c in CAMPOS))
    for i, nombre in piezas:
        n = numeros.get(i)
        lineas.append(f"· {nombre}: " + (", ".join(_cuenta(n.get(c), c) for c in CAMPOS) if n else "todavía sin datos"))
    return lineas, {"seguidores": seguidores, **total}


def _piezas(red, sin_id):
    """[(id en la red, nombre)] de los videos recientes, primero el más nuevo."""
    fichas, r = datos.fichas(), []
    for id_, e in datos.leer_estado()["episodios"].items():
        for p in e["piezas"]:
            v = p["ids"].get(red)
            if v and v not in sin_id and datos.horas_desde(p["fecha"]) < DIAS * 24:
                r.append((p["fecha"], v, f"{fichas[id_]['titulo']}, parte {1 if p['parte'] == 'parte_1' else 2}"))
    return [(v, nombre) for _, v, nombre in sorted(r, reverse=True)]


def armar(s, sin_id, antes):
    """Devuelve (secciones, resumen por red) sin enviar ni guardar nada."""
    partes, resumen = [], {}
    for red, modulo in s.redes.items():
        lineas, resumen[red] = _seccion(red, modulo, _piezas(red, sin_id), antes.get(red, {}))
        partes.append("\n".join(lineas))
    return partes, resumen


def reporte(s, sin_id):
    momento = turno.ahora()
    hoy, historial = turno.dia(momento), datos.leer("datos/reporte.json", {})
    previos = [d for d in historial if d < hoy]
    antes = historial[max(previos)] if previos else {}
    partes, resumen = armar(s, sin_id, antes)
    titulo = f"Reporte del {momento.day} de {MESES[momento.month - 1]}, videos de los últimos {DIAS} días"
    s.bot.enviar("\n\n".join([titulo, *partes]))
    historial[hoy] = resumen
    datos.guardar("datos/reporte.json", historial)
    turno.anotar("reporte", momento)
    s.persistir(f"Reporte {hoy}")
