"""TikTok y la página de Facebook por medio de Buffer, que tiene las aplicaciones auditadas.

Buffer recibe el archivo, crea la publicación y la envía en segundo plano, así que hay que esperar su confirmación.
No permite leer comentarios: los votos de TikTok se anotan con /tiktok, y los de Facebook no se cuentan.
"""
import base64
import logging
import os
import time

from . import PublicacionDudosa, instagram
from ..red import ErrorRed, pedir

API, SUBIDAS = "https://api.buffer.com", "https://uploads.buffer.com/uploads"
LOTE = 25  # Buffer admite 30 consultas con nombre por petición
log = logging.getLogger("clqs")


def _cab():
    return {"Authorization": f"Bearer {os.environ['BUFFER_API_KEY']}"}


def _consulta(texto, variables=None, **kw):
    d = pedir("POST", API, headers=_cab(), json={"query": texto, "variables": variables or {}}, **kw).json()
    if d.get("errors"):
        raise ErrorRed("Buffer: " + "; ".join(e.get("message", "error") for e in d["errors"])[:300])
    return d["data"]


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


def _numeros(ids):
    campos = " ".join(f"p{n}: post(input: {{id: $i{n}}}) {{ metricsUpdatedAt metrics {{ type value }} }}" for n in range(len(ids)))
    d = _consulta(f"query N({', '.join(f'$i{n}: PostId!' for n in range(len(ids)))}) {{ {campos} }}", {f"i{n}": i for n, i in enumerate(ids)})
    r = {}
    for n, i in enumerate(ids):
        p = d[f"p{n}"] or {}
        m = {x["type"]: int(x["value"]) for x in p.get("metrics") or []}
        log.info("Buffer, %s, actualizado %s: %s", i, p.get("metricsUpdatedAt"), m)
        vistas = m.get("views", m.get("impressions"))
        if vistas:  # antes de la primera lectura Buffer da todo en cero, y un cero así no es un dato
            r[i] = {"vistas": vistas, "likes": m.get("reactions", m.get("likes")), "compartidos": m.get("shares")}
    return r


def direccion(video):
    """Deja el archivo en Buffer y devuelve su dirección, para redes que prefieren ir a buscarlo."""
    org = _consulta("query { account { organizations { id } } }")["account"]["organizations"][0]["id"]
    nodos = _consulta("query U($o: OrganizationId!, $i: [AssetId!]!) { assets(input: {organizationId: $o, ids: $i}) { edges { node { source } } } }",
                      {"o": org, "i": [_archivo(org, video)]})["assets"]["edges"]
    if not nodos or not nodos[0]["node"].get("source"):
        raise ErrorRed("Buffer no dio la dirección del video")
    return nodos[0]["node"]["source"]


class Red:
    def __init__(self, servicio, nombre, cuenta, metadatos):
        self.servicio, self.nombre, self.metadatos = servicio, nombre, metadatos
        self.cuenta = cuenta  # nunca publicar en otra cuenta que alguien conecte a Buffer

    def _canal(self):
        """(organización, canal) del programa."""
        for org in _consulta("query { account { organizations { id } } }")["account"]["organizations"]:
            canales = _consulta("query C($o: OrganizationId!) { channels(input: {organizationId: $o}) { id name displayName service } }",
                                {"o": org["id"]})["channels"]
            for c in canales:
                if c["service"] == self.servicio and self.cuenta.lower() in [(c.get(k) or "").lstrip("@").lower() for k in ("name", "displayName")]:
                    return org["id"], c["id"]
        raise ErrorRed(f"Buffer no tiene conectada la cuenta de {self.nombre} «{self.cuenta}»")

    def subir(self, video, titulo, descripcion, etiquetas):
        org, canal = self._canal()
        archivo = _archivo(org, video)
        entrada = {"channelId": canal, "text": f"{titulo}\n\n{descripcion}"[:2200], "assets": [{"video": {"id": archivo}}],
                   "mode": "shareNow", "schedulingType": "automatic", "needsApproval": False,
                   "metadata": {self.servicio: self.metadatos}}
        try:
            r = _consulta("mutation P($input: CreatePostInput!) { createPost(input: $input) { __typename "
                          "... on PostActionSuccess { post { id } } ... on MutationError { message } } }",
                          {"input": entrada}, intentos=1)["createPost"]
        except ErrorRed as e:
            if "Buffer:" in str(e) or (e.codigo and e.codigo < 500):
                raise
            raise PublicacionDudosa(f"Buffer no confirmó la publicación en {self.nombre}") from e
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
            raise PublicacionDudosa(f"Buffer recibió el video, pero no pude confirmar que saliera en {self.nombre}") from e
        if p["status"] == "sent":
            return id_
        if p["status"] == "error":
            raise ErrorRed(f"{self.nombre} rechazó el video: {(p.get('error') or {}).get('message', 'sin detalle')}")
        raise PublicacionDudosa(f"Buffer recibió el video, pero todavía no confirma que saliera en {self.nombre}")

    def seguidores(self):
        """Buffer no los entrega. Los de Facebook se piden a Meta con la clave de Instagram, que es de la misma página."""
        return instagram.seguidores_pagina() if self.servicio == "facebook" else None

    def numeros(self, ids):
        """Buffer actualiza una vez al día: un video nuevo tarda hasta 24 horas en tener números."""
        r, fallos = {}, []
        for n in range(0, len(ids), LOTE):
            lote = ids[n:n + LOTE]
            try:
                r |= _numeros(lote)
            except ErrorRed:
                if len(ids) == 1:
                    raise
                for i in lote:  # una publicación borrada no tapa las demás
                    try:
                        r |= _numeros([i])
                    except ErrorRed as e:
                        log.warning("Buffer, %s: %s", i, e)
                        fallos.append(e)
        if len(fallos) == len(ids):
            raise fallos[0]
        return r

    def comprobar(self):
        self._canal()
        return f"cuenta {self.cuenta}, por Buffer"


tiktok = Red("tiktok", "TikTok", "ysichile", {"isAiGenerated": True})
facebook = Red("facebook", "Facebook", "¿Y si? Chile", {"type": "reel"})
