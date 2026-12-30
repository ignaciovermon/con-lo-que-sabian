"""YouTube Data API v3 y YouTube Analytics API. Ambas gratuitas."""
import logging
import os
import re
from datetime import date
from functools import lru_cache

from . import PublicacionDudosa
from ..red import ErrorRed, pedir

log = logging.getLogger("clqs")
API = "https://www.googleapis.com/youtube/v3"
LIMITE = 4500


@lru_cache(1)
def token():
    return pedir("POST", "https://oauth2.googleapis.com/token", data={
        "client_id": os.environ["YOUTUBE_CLIENT_ID"], "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"],
        "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"], "grant_type": "refresh_token"}).json()["access_token"]


def _cab():
    return {"Authorization": f"Bearer {token()}"}


def subir(video, titulo, descripcion, etiquetas, privacidad="public"):
    contenido = open(video, "rb").read()
    total = len(contenido)
    r = pedir("POST", "https://www.googleapis.com/upload/youtube/v3/videos",
              params={"uploadType": "resumable", "part": "snippet,status"},
              headers={**_cab(), "X-Upload-Content-Length": str(total), "X-Upload-Content-Type": "video/mp4"},
              json={"snippet": {"title": titulo[:100], "description": descripcion[:LIMITE], "tags": etiquetas,
                                "categoryId": "27", "defaultLanguage": "es", "defaultAudioLanguage": "es"},
                    "status": {"privacyStatus": privacidad, "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}})
    sesion, desde = r.headers["Location"], 0
    for _ in range(4):
        try:
            r = pedir("PUT", sesion, intentos=1, timeout=600, allow_redirects=False, data=contenido[desde:],
                      headers={"Content-Type": "video/mp4", "Content-Range": f"bytes {desde}-{total - 1}/{total}"})
        except ErrorRed as e:
            if e.codigo in (400, 401, 403):
                raise
            try:  # se cortó: preguntar cuánto llegó
                r = pedir("PUT", sesion, espera=5, allow_redirects=False, headers={"Content-Range": f"bytes */{total}"})
            except ErrorRed:
                continue
        if r.status_code in (200, 201):
            return r.json()["id"]
        if m := re.search(r"-(\d+)$", r.headers.get("Range", "")):
            desde = int(m[1]) + 1
    raise PublicacionDudosa("YouTube no confirmó la subida")


def comentarios(video_id):
    r, pagina = [], None
    while True:
        d = pedir("GET", f"{API}/commentThreads", headers=_cab(), params={
            "part": "snippet", "videoId": video_id, "maxResults": 100, "textFormat": "plainText",
            **({"pageToken": pagina} if pagina else {})}).json()
        for h in d.get("items", []):
            c = h["snippet"]["topLevelComment"]["snippet"]
            autor = c.get("authorChannelId", {}).get("value") or c.get("authorDisplayName", "")
            r.append(("youtube", autor, c["publishedAt"], c["textOriginal"]))
        pagina = d.get("nextPageToken")
        if not pagina:
            return r


def metricas(ids, desde, hasta):
    """Por video: vistas, segundos vistos de media, porcentaje visto y seguidores ganados."""
    d = pedir("GET", "https://youtubeanalytics.googleapis.com/v2/reports", headers=_cab(), params={
        "ids": "channel==MINE", "startDate": desde, "endDate": hasta, "dimensions": "video", "filters": "video==" + ",".join(ids),
        "metrics": "views,averageViewDuration,averageViewPercentage,subscribersGained"}).json()
    return {f[0]: dict(zip(("vistas", "segundos", "porcentaje", "seguidores"), f[1:])) for f in d.get("rows", [])}


def seguidores():
    """YouTube redondea a 3 cifras a partir de 1.000 suscriptores."""
    d = pedir("GET", f"{API}/channels", headers=_cab(), params={"part": "statistics", "mine": "true"}).json()
    return int(d["items"][0]["statistics"]["subscriberCount"])


def numeros(ids):
    r = {}
    for n in range(0, len(ids), 50):
        d = pedir("GET", f"{API}/videos", headers=_cab(), params={"part": "statistics", "id": ",".join(ids[n:n + 50])}).json()
        for v in d.get("items", []):
            e = v["statistics"]
            r[v["id"]] = {"vistas": int(e.get("viewCount", 0)), "likes": int(e["likeCount"]) if "likeCount" in e else None, "compartidos": None}
    # Los compartidos solo están en Analytics, que tarda 2 o 3 días
    try:
        d = pedir("GET", "https://youtubeanalytics.googleapis.com/v2/reports", headers=_cab(), params={
            "ids": "channel==MINE", "startDate": "2026-12-01", "endDate": date.today().isoformat(), "dimensions": "video",
            "filters": "video==" + ",".join(ids), "metrics": "views,shares"}).json()
    except ErrorRed as e:
        log.warning("YouTube, compartidos: %s", e)
        d = {}
    for video, _, compartidos in d.get("rows") or []:
        if video in r:
            r[video]["compartidos"] = compartidos
    return r


def comprobar():
    d = pedir("GET", f"{API}/channels", headers=_cab(), params={"part": "snippet,status", "mine": "true"}).json()
    return "canal " + d["items"][0]["snippet"]["title"]
