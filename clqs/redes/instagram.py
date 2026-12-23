"""Instagram Graph API con Facebook Login. Sube el archivo directamente, sin dirección pública."""
import os
import time

from . import PublicacionDudosa
from ..datos import CONFIG
from ..red import ErrorRed, pedir

VER = CONFIG["api_instagram"]
API = f"https://graph.facebook.com/{VER}"


def _cab():
    return {"Authorization": f"OAuth {os.environ['INSTAGRAM_TOKEN']}"}


def _usuario():
    return os.environ["INSTAGRAM_USER_ID"]


def subir(video, titulo, descripcion, etiquetas):
    contenido = open(video, "rb").read()
    c = pedir("POST", f"{API}/{_usuario()}/media", headers=_cab(), params={"upload_type": "resumable"},
              data={"media_type": "REELS", "caption": descripcion[:2200]}).json()
    pedir("POST", c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{VER}/{c['id']}", timeout=600, data=contenido,
          headers={**_cab(), "offset": "0", "file_size": str(len(contenido))})
    for n in range(40):
        e = pedir("GET", f"{API}/{c['id']}", headers=_cab(), params={"fields": "status_code,status"}).json()
        if e.get("status_code") == "FINISHED":
            break
        if e.get("status_code") in ("ERROR", "EXPIRED"):
            raise ErrorRed(f"Instagram no pudo procesar el video: {e.get('status')}")
        time.sleep(min(5 + n, 20))
    else:
        raise ErrorRed("Instagram tardó demasiado en procesar el video")
    try:
        return pedir("POST", f"{API}/{_usuario()}/media_publish", intentos=1, headers=_cab(), data={"creation_id": c["id"]}).json()["id"]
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


def metricas(ids, desde, hasta):
    r = {}
    for i in ids:
        d = pedir("GET", f"{API}/{i}/insights", headers=_cab(), params={"metric": "views,ig_reels_avg_watch_time"}).json()
        v = {m["name"]: m["values"][0]["value"] for m in d.get("data", [])}
        r[i] = {"vistas": v.get("views"), "segundos": round(v.get("ig_reels_avg_watch_time", 0) / 1000, 1)}
    return r


def comprobar():
    d = pedir("GET", f"{API}/{_usuario()}", headers=_cab(), params={"fields": "username"}).json()
    return "cuenta @" + d["username"]
