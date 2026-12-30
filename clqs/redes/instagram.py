"""Instagram Graph API con Facebook Login. Sube el archivo directamente, sin dirección pública."""
import logging
import os
import time

from . import PublicacionDudosa, buffer
from ..datos import CONFIG
from ..red import ErrorRed, pedir

VER = CONFIG["api_instagram"]
log = logging.getLogger("clqs")
API = f"https://graph.facebook.com/{VER}"


def _cab():
    return {"Authorization": f"OAuth {os.environ['INSTAGRAM_TOKEN']}"}


def _usuario():
    return os.environ["INSTAGRAM_USER_ID"]


def _crear(params=None, **datos):
    return pedir("POST", f"{API}/{_usuario()}/media", headers=_cab(), params=params, data={"media_type": "REELS", **datos}).json()


def _esperar(id_, veces=40):
    for n in range(veces):
        e = pedir("GET", f"{API}/{id_}", headers=_cab(), params={"fields": "status_code,status"}).json()
        if e.get("status_code") == "FINISHED":
            return
        if e.get("status_code") in ("ERROR", "EXPIRED"):
            raise ErrorRed(f"Instagram no pudo procesar el video: {e.get('status')}")
        time.sleep(min(5 + n, 20))
    raise ErrorRed("Instagram tardó demasiado en procesar el video")


def _preparar(video, texto):
    """Entrega el video y espera a que Instagram lo procese. Devuelve lo que hay que publicar."""
    contenido = open(video, "rb").read()
    c = _crear({"upload_type": "resumable"}, caption=texto)
    try:
        pedir("POST", c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{VER}/{c['id']}", timeout=600, data=contenido,
              headers={**_cab(), "offset": "0", "file_size": str(len(contenido))})
    except ErrorRed as rechazo:
        if "ProcessingFailedError" not in str(rechazo):
            raise
        # Meta a veces se rinde con videos buenos: puede terminar después, o ir a buscarlo a una dirección
        log.warning("Instagram rechazó la subida directa: %s", rechazo)
        try:
            _esperar(c["id"], 12)
            return c["id"]
        except ErrorRed as e:
            log.warning("Tampoco terminó de procesarla: %s", e)
        if not os.environ.get("BUFFER_API_KEY"):
            raise
        c = _crear(caption=texto, video_url=buffer.direccion(video))
    _esperar(c["id"])
    return c["id"]


def subir(video, titulo, descripcion, etiquetas):
    id_ = _preparar(video, descripcion[:2200])
    try:
        return pedir("POST", f"{API}/{_usuario()}/media_publish", intentos=1, headers=_cab(), data={"creation_id": id_}).json()["id"]
    except ErrorRed as e:
        if e.codigo and e.codigo < 500:
            raise
        raise PublicacionDudosa("Instagram no confirmó la publicación") from e


def comentarios(media_id):
    r, url, params = [], f"{API}/{media_id}/comments", {"fields": "text,timestamp,username,from", "limit": 50}
    while url:
        d = pedir("GET", url, headers=_cab(), params=params).json()
        for c in d.get("data", []):
            autor = (c.get("from") or {}).get("id") or c.get("username") or c["id"]
            r.append(("instagram", autor, c["timestamp"], c.get("text", "")))
        despues = d.get("paging", {}).get("cursors", {}).get("after") if d.get("data") else None
        if not despues or params.get("after") == despues:
            return r
        params = {**params, "after": despues}


def total_comentarios(media_id):
    """Los que Instagram dice que hay, con las respuestas: sirve para saber si está ocultando alguno."""
    return pedir("GET", f"{API}/{media_id}", headers=_cab(), params={"fields": "comments_count"}).json().get("comments_count", 0)


def metricas(ids, desde, hasta):
    r = {}
    for i in ids:
        d = pedir("GET", f"{API}/{i}/insights", headers=_cab(), params={"metric": "views,ig_reels_avg_watch_time"}).json()
        v = {m["name"]: m["values"][0]["value"] for m in d.get("data", [])}
        r[i] = {"vistas": v.get("views"), "segundos": round(v.get("ig_reels_avg_watch_time", 0) / 1000, 1)}
    return r


def seguidores():
    return pedir("GET", f"{API}/{_usuario()}", headers=_cab(), params={"fields": "followers_count"}).json()["followers_count"]


def seguidores_pagina():
    """De la página de Facebook del canal: la clave guardada es de esa página."""
    return pedir("GET", f"{API}/me", headers=_cab(), params={"fields": "followers_count"}).json()["followers_count"]


def numeros(ids):
    r, fallo = {}, None
    for i in ids:
        try:
            d = pedir("GET", f"{API}/{i}/insights", headers=_cab(), params={"metric": "views,likes,shares"}).json()
        except ErrorRed as e:  # un video borrado no tapa los demás
            fallo = e
            continue
        v = {m["name"]: m["values"][0]["value"] for m in d.get("data", [])}
        r[i] = {"vistas": v.get("views"), "likes": v.get("likes"), "compartidos": v.get("shares")}
    if fallo and not r:
        raise fallo
    return r


def comprobar():
    try:
        d = pedir("GET", f"{API}/{_usuario()}", headers=_cab(), params={"fields": "username"}).json()
    except ErrorRed as e:
        raise ErrorRed(f"{_dueno()}. {e}", e.codigo) from e
    return "cuenta @" + d["username"]


def _dueno():
    """De quién es la clave guardada: con esto se sabe cuál de los dos secretos corregir."""
    def yo(campos):
        return pedir("GET", f"{API}/me", headers=_cab(), params={"fields": campos}).json()
    try:
        d = yo("name,instagram_business_account{username}")
    except ErrorRed:
        try:
            return f"la clave es de {yo('name')['name']}, no de una página"
        except ErrorRed:
            return "la clave no es válida"
    cuenta = d.get("instagram_business_account")
    if not cuenta:
        return f"la clave es de la página {d['name']}, sin Instagram a la vista"
    return f"la clave es de la página {d['name']} y ve a @{cuenta.get('username')}: revisa INSTAGRAM_USER_ID"
