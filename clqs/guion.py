"""Convierte una ficha verificada en un episodio JSON con Gemini y lo valida."""
import json
import logging
import os
import re

from .datos import CONFIG, RAIZ
from .escenarios import CLIMAS, LUGARES, TONOS
from .objetos import OBJETOS
from .personajes import CARAS, GESTOS
from .red import pedir
from .validar import CAMARAS, validar

log = logging.getLogger("clqs")
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"


class GuionInvalido(RuntimeError):
    pass


def llamar_gemini(prompt):
    r = pedir("POST", URL, espera=15, timeout=240,
              headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
              json={"model": CONFIG["modelo_guion"], "input": prompt, "store": False,
                    "response_format": {"type": "text", "mime_type": "application/json"}})
    return texto_de(r.json())


def texto_de(respuesta):
    partes = [b.get("text", "") for paso in respuesta.get("steps", []) if paso.get("type") == "model_output"
              for b in paso.get("content", []) if b.get("type", "text") == "text"]
    if not partes:
        raise GuionInvalido(f"Gemini no devolvió texto (estado: {respuesta.get('status')})")
    return "".join(partes)


def leer_json(texto):
    texto = re.sub(r"^\s*```(?:json)?|```\s*$", "", texto.strip())
    return json.loads(texto)


def catalogo(ficha):
    """Qué se puede dibujar en esta historia y dónde."""
    d = ficha["dibujo"]
    capas = {n: OBJETOS[n].capa for n in d["objetos"]}
    r = ["Lugares, con lo que admite cada uno:"]
    for n in d["lugares"]:
        lugar = LUGARES[n]
        cabe = (["personajes"] if lugar.suelo else []) + [o for o, c in capas.items() if c in ("suelo", "agua") and getattr(lugar, c)]
        r.append(f"- {n}: {', '.join(cabe) or 'solo iconos o cartel'}")
    if d.get("puntos"):
        r.append(f"- mapa: sin personajes ni objetos, con `ruta` entre {', '.join(d['puntos'])}")
    r.append("Personajes: " + ", ".join(f"{k} ({'grupo de ' + str(p['grupo']) if 'grupo' in p else p.get('nombre', 'una persona')})" for k, p in d["elenco"].items()))
    for titulo, lista in (("Para llevar en la mano (`lleva`)", [o for o, c in capas.items() if c == "mano"]), ("Para `iconos`", list(capas)),
                          ("gesto", GESTOS), ("cara", CARAS), ("clima", CLIMAS), ("tono", TONOS), ("camara", CAMARAS)):
        r.append(f"{titulo}: {', '.join(lista) or 'ninguno'}")
    return "\n".join(r)


def _reglas(base, ficha):
    """Deja en el prompt solo las reglas del tipo de historia: pasada o de futuro."""
    otro = "PASADO" if ficha.get("tipo") == "futuro" else "FUTURO"
    base = re.sub(rf"<{otro}>.*?</{otro}>\n?", "", base, flags=re.S)
    base = re.sub(r"</?(?:PASADO|FUTURO)>\n?", "", base)
    real = ficha["opcion_real"]
    return base.replace("{{REAL}}", real).replace("{{OTRA}}", "B" if real == "A" else "A")


def numeracion(ep):
    """La persona ve las escenas numeradas de corrido; el modelo, por partes."""
    n, r = 1, []
    for parte in ("parte_1", "parte_2_real", "parte_2_alternativa"):
        fin = n + len(ep[parte]["escenas"]) - 1
        r.append(f"{parte}, de la {n} a la {fin}")
        n = fin + 1
    return "Las escenas se numeran de corrido: " + "; ".join(r) + "."


def escribir(ficha, correccion=None, anterior=None, llamar=llamar_gemini):
    """Pide el guion hasta que pase el validador. `correccion` es el comentario de la persona que revisó."""
    base = (RAIZ / "prompts/prompt_maestro.md").read_text(encoding="utf-8")
    base = _reglas(base, ficha).replace("{{CATALOGO}}", catalogo(ficha))
    base = base.replace("{{FICHA}}", json.dumps(ficha, ensure_ascii=False, indent=1))
    extra = ""
    if anterior is not None:
        extra = ("\n\nVERSIÓN RECHAZADA:\n" + json.dumps(anterior, ensure_ascii=False)
                 + "\n\nLa persona que revisa pide: " + (correccion or "otra versión, con otro gancho")
                 + "\n" + numeracion(anterior)
                 + "\nEscribe el episodio completo de nuevo, sin salirte de la ficha.")
    errores = []
    for n in range(1, CONFIG["intentos_guion"] + 1):
        salida = llamar(base + extra)
        try:
            ep = leer_json(salida)
            errores, duraciones = validar(ep, ficha)
            if ep["id"] != ficha["id"]:
                errores.append(f"id debe ser {ficha['id']}")
        except (json.JSONDecodeError, KeyError, TypeError, IndexError, AttributeError) as e:
            errores = [f"JSON con estructura incorrecta: {type(e).__name__} {e}"]
        if not errores:
            log.info("Guion de %s válido al intento %d: %s", ficha["id"], n, duraciones)
            return ep
        log.warning("Guion de %s, intento %d con %d errores: %s", ficha["id"], n, len(errores), errores[:5])
        extra = ("\n\nTU VERSIÓN ANTERIOR:\n" + salida + "\n\nCorrige estos errores y devuelve el JSON completo:\n- "
                 + "\n- ".join(errores) + (f"\n\nMantén también este pedido: {correccion}" if correccion else ""))
    raise GuionInvalido(f"{ficha['id']}: {len(errores)} errores tras {n} intentos. Primero: {errores[0]}")
