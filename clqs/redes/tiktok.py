"""TikTok por medio de Buffer, que tiene la aplicación auditada: TikTok no la aprueba para uso personal.

Buffer recibe el archivo, crea la publicación y la envía en segundo plano, así que hay que esperar su confirmación.
No permite leer comentarios: los votos de TikTok se anotan con /tiktok.
"""
import base64
import os
import time

from . import PublicacionDudosa
from ..red import ErrorRed, pedir

API, SUBIDAS = "https://api.buffer.com", "https://uploads.buffer.com/uploads"
USUARIO = "ysichile"  # nunca publicar en otra cuenta que alguien conecte a Buffer


def _cab():
    return {"Authorization": f"Bearer {os.environ['BUFFER_API_KEY']}"}


def _consulta(texto, variables=None, **kw):
    d = pedir("POST", API, headers=_cab(), json={"query": texto, "variables": variables or {}}, **kw).json()
    if d.get("errors"):
        raise ErrorRed("Buffer: " + "; ".join(e.get("message", "error") for e in d["errors"])[:300])
    return d["data"]


def _canal():
    """(organización, canal) de TikTok del programa."""
    for org in _consulta("query { account { organizations { id } } }")["account"]["organizations"]:
        canales = _consulta("query C($o: OrganizationId!) { channels(input: {organizationId: $o}) { id name displayName service } }",
                            {"o": org["id"]})["channels"]
        for c in canales:
            if c["service"] == "tiktok" and USUARIO in [(c.get(k) or "").lstrip("@").lower() for k in ("name", "displayName")]:
                return org["id"], c["id"]
    raise ErrorRed(f"Buffer no tiene conectado el TikTok @{USUARIO}")


def _archivo(org, video):
    contenido = open(video, "rb").read()

    def b64(t):
        return base64.b64encode(t.encode()).decode()
    a = pedir("POST", SUBIDAS, timeout=600, data=contenido, headers={
        **_cab(), "Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream", "Upload-Length": str(len(contenido)),
        "Upload-Metadata": f"filename {b64('video.mp4')},organizationId {b64(org)}"}).json()
    for n in range(20):
        if a["status"] == "ready":
            return a["id"]
        if a["status"] == "failed":
            break
        time.sleep(min(5 * 2 ** n, 60))
        nodos = _consulta("query A($o: OrganizationId!, $i: [AssetId!]!) { assets(input: {organizationId: $o, ids: $i}) { edges { node { id status } } } }",
                          {"o": org, "i": [a["id"]]})["assets"]["edges"]
        a = nodos[0]["node"] if nodos else a
    raise ErrorRed("Buffer no pudo procesar el video")


def subir(video, titulo, descripcion, etiquetas):
    org, canal = _canal()
    archivo = _archivo(org, video)
    entrada = {"channelId": canal, "text": f"{titulo}\n\n{descripcion}"[:2200], "assets": [{"video": {"id": archivo}}],
               "mode": "shareNow", "schedulingType": "automatic", "needsApproval": False,
               "metadata": {"tiktok": {"isAiGenerated": True}}}
    try:
        r = _consulta("mutation P($input: CreatePostInput!) { createPost(input: $input) { __typename "
                      "... on PostActionSuccess { post { id } } ... on MutationError { message } } }",
                      {"input": entrada}, intentos=1)["createPost"]
    except ErrorRed as e:
        if "Buffer:" in str(e) or (e.codigo and e.codigo < 500):
            raise
        raise PublicacionDudosa("Buffer no confirmó la publicación en TikTok") from e
    if "post" not in r:
        raise ErrorRed(f"Buffer rechazó el video: {r.get('message', r['__typename'])}")
    id_ = r["post"]["id"]
    try:
        for n in range(40):  # unos 10 minutos
            time.sleep(min(5 + n, 20))
            p = _consulta("query E($i: PostId!) { post(input: {id: $i}) { status error { message } } }", {"i": id_})["post"]
            if p["status"] in ("sent", "error"):
                break
    except ErrorRed as e:
        raise PublicacionDudosa("Buffer recibió el video, pero no pude confirmar que saliera en TikTok") from e
    if p["status"] == "sent":
        return id_
    if p["status"] == "error":
        raise ErrorRed(f"TikTok rechazó el video: {(p.get('error') or {}).get('message', 'sin detalle')}")
    raise PublicacionDudosa("Buffer recibió el video, pero todavía no confirma que saliera en TikTok")


def comprobar():
    _canal()
    return f"cuenta @{USUARIO}, por Buffer"
