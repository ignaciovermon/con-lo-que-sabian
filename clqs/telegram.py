"""Bot de Telegram: es el panel de control. Solo obedece al chat configurado."""
import json
import os
import re

from .red import ErrorRed, pedir

AYUDA = """No entendí ese mensaje. Puedes:
· Pulsar Aprobar o Descartar en un guion.
· Responder a un guion con lo que quieres cambiar, por ejemplo: en la escena 7 muestra el mapa.
· Escribir /temas para ver las historias disponibles.
· Escribir /tema Rancagua para que esa historia sea la siguiente.
· Escribir /idea y un tema nuevo para guardarlo; se investiga antes de producirlo.
· Escribir /tiktok 12 8 con los votos A y B que viste en TikTok.
· Escribir /estado."""


def _api(metodo, archivos=None, **datos):
    return pedir("POST", f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}/{metodo}",
                 data=datos, files=archivos, timeout=180).json()["result"]


def _chat():
    return int(os.environ["TELEGRAM_CHAT_ID"])


def trozos(texto, limite=4000):
    r, actual = [], ""
    for linea in texto.split("\n"):
        if actual and len(actual) + len(linea) + 1 > limite:
            r.append(actual)
            actual = linea
        else:
            actual = f"{actual}\n{linea}" if actual else linea
    return r + [actual]


def enviar(texto, botones=None):
    partes = trozos(texto)
    for i, p in enumerate(partes):
        extra = {}
        if botones and i == len(partes) - 1:
            extra["reply_markup"] = json.dumps({"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in botones]]})
        _api("sendMessage", chat_id=_chat(), text=p, link_preview_options='{"is_disabled": true}', **extra)


def enviar_foto(ruta, texto=""):
    with open(ruta, "rb") as f:
        _api("sendDocument", {"document": f}, chat_id=_chat(), caption=texto[:1000])


def poner_foto(ruta):
    """Foto de perfil del propio bot."""
    with open(ruta, "rb") as f:
        _api("setMyProfilePhoto", {"foto": f}, photo=json.dumps({"type": "static", "photo": "attach://foto"}))


def poner_menu():
    """Lista de órdenes que Telegram muestra al escribir una barra."""
    menu = {"temas": "Ver las historias disponibles", "tema": "Adelantar una historia: /tema Rancagua", "idea": "Guardar un tema nuevo por investigar",
            "tiktok": "Anotar votos de TikTok: /tiktok 12 8", "estado": "Ver los episodios"}
    _api("setMyCommands", commands=json.dumps([{"command": k, "description": v} for k, v in menu.items()]))


def enviar_video(ruta, texto=""):
    """Como documento, para que Telegram no lo comprima."""
    with open(ruta, "rb") as f:
        _api("sendDocument", {"document": f}, chat_id=_chat(), caption=texto[:1000])


def leer(desde):
    """Devuelve (acciones, siguiente desplazamiento). Telegram guarda los mensajes 24 horas."""
    acciones = []
    while novedades := _api("getUpdates", offset=desde, limit=100, timeout=0,
                            allowed_updates='["message","callback_query"]'):
        for u in novedades:
            desde = u["update_id"] + 1
            if a := interpretar(u, _chat()):
                acciones.append(a)
            if q := u.get("callback_query"):
                try:
                    _api("answerCallbackQuery", callback_query_id=q["id"])
                except ErrorRed:
                    pass  # el aviso del botón caduca a los pocos segundos; la orden ya quedó leída
    return acciones, desde


def interpretar(u, chat):
    if q := u.get("callback_query"):
        m = re.fullmatch(r"(ok|no):([a-z0-9-]+):(\d+)", q.get("data", ""))
        if not m or q["from"]["id"] != chat:
            return None
        return {"accion": "aprobar" if m[1] == "ok" else "descartar", "id": m[2], "version": int(m[3])}
    m = u.get("message") or {}
    if m.get("chat", {}).get("id") != chat or m.get("from", {}).get("id") != chat or not m.get("text"):
        return None
    texto = m["text"].strip()
    if texto.startswith("/estado"):
        return {"accion": "estado"}
    if v := re.fullmatch(r"/(temas|tema|idea)(?:@\w+)?(?:\s+(.+))?", texto, re.S):
        resto = " ".join((v[2] or "").split())[:300]
        if v[1] == "idea":
            return {"accion": "idea", "texto": resto} if resto else {"accion": "ayuda"}
        return {"accion": "tema", "texto": resto} if v[1] == "tema" and resto else {"accion": "temas"}
    if v := re.fullmatch(r"/tiktok\s+(\d+)\s+(\d+)", texto):
        return {"accion": "tiktok", "A": int(v[1]), "B": int(v[2])}
    citado = re.search(r"ID: ([a-z0-9-]+)(?: · v(\d+))?", (m.get("reply_to_message") or {}).get("text", ""))
    if v := re.fullmatch(r"(aprobar|aprobado|apruebo|descartar|descarto)(?: (?:el )?guion)?[.!]?", texto.lower().replace("guión", "guion")):
        return {"accion": "aprobar" if v[1].startswith("apr") else "descartar", "id": citado and citado[1],
                "version": int(citado[2]) if citado and citado[2] else None}
    if citado:
        if not texto.startswith("/"):
            return {"accion": "corregir", "id": citado[1], "texto": texto}
    return {"accion": "ayuda"}
