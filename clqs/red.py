"""Peticiones HTTP con reintentos y sin dejar claves en los registros."""
import logging
import os
import re
import time

import requests

log = logging.getLogger("clqs")
REINTENTAR = {429, 500, 502, 503, 504}


class ErrorRed(RuntimeError):
    def __init__(self, mensaje, codigo=None):
        super().__init__(mensaje)
        self.codigo = codigo


def agente():
    """Wikimedia exige que los programas se identifiquen con un contacto. Se define en la variable CONTACTO."""
    contacto = os.environ.get("CONTACTO", "").strip()
    return "clqs-bot/1.0" + (f" ({contacto})" if contacto else "")


def limpiar(texto):
    """Quita tokens de direcciones y mensajes antes de mostrarlos."""
    texto = re.sub(r"/bot[^/\s]+/", "/bot***/", texto)
    return re.sub(r"((?:access_token|client_secret|refresh_token|key|token)=)[^&\s]+", r"\1***", texto)


def pedir(metodo, url, intentos=4, espera=3, **kw):
    """Repite ante cortes y cuotas. Usa intentos=1 en llamadas que publican, para no duplicar."""
    kw.setdefault("timeout", 60)
    kw["headers"] = {"User-Agent": agente(), **kw.get("headers", {})}
    for n in range(1, intentos + 1):
        try:
            r = requests.request(metodo, url, **kw)
        except requests.RequestException as e:
            error, pausa = ErrorRed(limpiar(f"{metodo} {url}: {e}")), espera * 2 ** (n - 1)
        else:
            if r.status_code < 400:
                return r
            error = ErrorRed(limpiar(f"{metodo} {url}: {r.status_code} {r.text[:400]}"), r.status_code)
            if r.status_code not in REINTENTAR:
                raise error
            pedido = r.headers.get("Retry-After", "")
            pausa = min(int(pedido), 120) if pedido.isdigit() else espera * 2 ** (n - 1)
        if n < intentos:
            log.warning("Intento %d de %d falló: %s", n, intentos, error)
            time.sleep(pausa)
    raise error
