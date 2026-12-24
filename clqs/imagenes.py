"""Fotos de archivo de Wikimedia: solo dominio público, CC0 y CC BY.

Dos vías: el buscador de Commons, que a menudo está saturado, y las fotos de los artículos de Wikipedia de cada ficha.
"""
import hashlib
import html
import logging
import re
import time

from .datos import RAIZ
from .red import ErrorRed, pedir

log = logging.getLogger("clqs")
API = "https://commons.wikimedia.org/w/api.php"
WIKIPEDIA = "https://en.wikipedia.org/w/api.php"
DATOS_FOTO = {"action": "query", "format": "json", "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1280,
              "iiextmetadatafilter": "LicenseShortName|Artist|DateTimeOriginal|ImageDescription", "maxlag": 5}
PERMITIDA = re.compile(r"^(public domain|pd\b|cc0|cc[ -]by[ -]\d|no restrictions|no known copyright)", re.I)
_buscadas, _negadas = {}, set()


def licencia_permitida(nombre):
    """Fuera SA, NC y ND: obligarían a ceder el video, impedirían monetizarlo o recortar la foto."""
    return bool(PERMITIDA.match(nombre.strip()))


def _texto(meta, campo):
    t = html.unescape(re.sub(r"<[^>]+>", " ", str(meta.get(campo, {}).get("value", ""))))
    return " ".join(t.split())


def miniatura(url, ancho):
    """Dirección de una miniatura de tamaño estándar: Wikimedia limita los originales y los demás tamaños."""
    url = url.split("?")[0]
    if "/thumb/" in url:
        return url
    base, a, b, nombre = url.rsplit("/", 3)
    lado = next(n for n in (1280, 960, 500, 330) if n <= max(ancho, 330))
    return f"{base}/thumb/{a}/{b}/{nombre}/{lado}px-{nombre}"


def candidatas(respuesta):
    r = []
    paginas = respuesta.get("query", {}).get("pages", {}).values()
    for p in sorted(paginas, key=lambda p: p.get("index", 0)):
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        licencia = _texto(meta, "LicenseShortName")
        if (info.get("mime") not in ("image/jpeg", "image/png") or info.get("width", 0) < 500 or max(info["width"], info.get("height", 0)) < 800
                or not licencia_permitida(licencia)):
            continue
        r.append({"url": miniatura(info.get("thumburl") or info["url"], info["width"]), "pagina": info["descriptionurl"],
                  "titulo": p["title"].removeprefix("File:"), "autor": _texto(meta, "Artist")[:120] or "autor desconocido",
                  "anio": _texto(meta, "DateTimeOriginal")[:40], "licencia": licencia,
                  "texto": _texto(meta, "ImageDescription")[:300]})
    return r


def _consultar(url, **parametros):
    for n in range(3):
        time.sleep(1 + 8 * n)  # cortesía con un servicio gratuito
        d = pedir("GET", url, espera=5, params={**DATOS_FOTO, **parametros}).json()
        if "error" not in d:  # Wikimedia avisa que está ocupado con un código 200
            return candidatas(d)
        log.warning("Wikimedia, intento %d: %s", n + 1, d["error"].get("code"))
    raise ErrorRed(f"Wikimedia no respondió: {d['error'].get('info')}")


def buscar(consulta):
    if consulta not in _buscadas:
        _buscadas[consulta] = _consultar(API, generator="search", gsrnamespace=6, gsrlimit=20, gsrsearch=f"{consulta} filetype:bitmap")
    return _buscadas[consulta]


def de_articulos(titulos):
    """Fotos usadas en esos artículos. No pasa por el buscador, así que casi nunca falla."""
    r = {}
    for t in titulos:
        try:
            for f in _consultar(WIKIPEDIA, generator="images", titles=t, gimlimit=50, redirects=1):
                r.setdefault(f["url"], f)
        except ErrorRed as e:
            log.warning("Artículo %s: %s", t, str(e)[:200])
    return list(r.values())


GENERICAS = {"ship", "photograph", "photo", "image", "file", "jpg", "png", "the", "and", "from", "with", "for", "new", "old"}


def _palabras(texto):
    return set(re.findall(r"[a-z]{3,}", texto.lower())) - GENERICAS


def _pertinencia(consulta, foto):
    return len(_palabras(consulta) & _palabras(foto["titulo"] + " " + foto["texto"]))


def _de_epoca(foto, ficha):
    """Fuera las fotos muy posteriores al suceso (o a `imagenes_hasta`, si la ficha lo trae) y los recortes de libros escaneados, que casi nunca vienen al caso."""
    fechas = re.findall(r"\b(1[5-9]\d\d|20\d\d)\b", foto["anio"])
    tope = ficha.get("imagenes_hasta") or (ficha["anio"] + 40 if ficha.get("anio") else None)
    return "Internet Archive Book" not in foto["autor"] and not (tope and fechas and int(fechas[0]) > tope)


def utiles(ficha):
    """Fotos libres y de la época que dan los artículos de la ficha."""
    return [f for f in de_articulos(ficha.get("articulos", [])) if _de_epoca(f, ficha)]


def buscador(ficha):
    """Devuelve elegir(consultas, usadas) para un episodio: la foto más pertinente que no se haya usado."""
    fallos, reserva = 0, utiles(ficha)

    def hallar(consulta):
        nonlocal fallos
        if fallos >= 2:
            return []
        try:
            return [f for f in buscar(consulta) if _de_epoca(f, ficha)]
        except ErrorRed as e:
            fallos += 1
            log.warning("Buscador de Commons caído: %s", str(e)[:200])
            return []

    def mejor(consulta, fotos, usadas, minimo):
        libres = [f for f in fotos if f["url"] not in usadas]
        f = max(libres, key=lambda f: _pertinencia(consulta, f), default=None)
        return f if f and _pertinencia(consulta, f) >= minimo else None

    def elegir(consultas, usadas):
        primera, *otras = consultas
        corta = " ".join(primera.split()[:-1])
        todas = hallar(primera) + reserva
        pocas = min(2, len(_palabras(primera)))
        foto = mejor(primera, todas, usadas, pocas)
        if not foto and " " in corta:
            foto = mejor(corta, hallar(corta), usadas, pocas)
        foto = foto or mejor(primera, reserva, usadas, 1)
        for c in otras:
            foto = foto or mejor(c, reserva, usadas, 1)
        foto = foto or mejor(primera, reserva, usadas, 0)
        for c in otras:
            foto = foto or mejor(c, hallar(c), usadas, min(2, len(_palabras(c))))
        if not foto and fallos and not reserva:
            raise ErrorRed("Wikimedia no respondió: ni el buscador ni los artículos dieron fotos")
        return foto
    return elegir


def descargar(foto):
    ruta = RAIZ / "cache" / (hashlib.sha256(foto["url"].encode()).hexdigest()[:20] + ".img")
    if foto["url"] in _negadas:
        raise ErrorRed("Wikimedia ya negó esta foto")
    if not ruta.exists():
        ruta.parent.mkdir(exist_ok=True)
        time.sleep(.5)
        try:
            contenido = pedir("GET", foto["url"], intentos=1, timeout=40).content
            if not contenido.startswith((b"\xff\xd8", b"\x89PNG")):
                raise ErrorRed(f"No es una imagen: {foto['url']}")
        except ErrorRed:
            _negadas.add(foto["url"])
            raise
        ruta.write_bytes(contenido)
    return ruta


def creditos(fotos):
    autores = dict.fromkeys(f"{f['autor']} ({f['licencia']})" for f in fotos if f["licencia"].lower().startswith("cc by"))
    if not fotos:
        return ""
    libre = ["archivo de dominio público"] if any(not f["licencia"].lower().startswith("cc by") for f in fotos) else []
    partes = [", ".join(autores)] * bool(autores) + libre
    return "Imágenes: " + " y ".join(partes) + ", vía Wikimedia Commons. Recortadas y viradas de color."
