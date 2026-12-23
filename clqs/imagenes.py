"""Fotos de archivo en Wikimedia Commons: solo dominio público, CC0 y CC BY."""
import hashlib
import html
import logging
import re
import time

from .datos import RAIZ
from .red import ErrorRed, pedir

log = logging.getLogger("clqs")
API = "https://commons.wikimedia.org/w/api.php"
PERMITIDA = re.compile(r"^(public domain|pd\b|cc0|cc[ -]by[ -]\d|no restrictions|no known copyright)", re.I)
_buscadas = {}


def licencia_permitida(nombre):
    """Fuera SA, NC y ND: obligarían a ceder el video, impedirían monetizarlo o recortar la foto."""
    return bool(PERMITIDA.match(nombre.strip()))


def _texto(meta, campo):
    t = html.unescape(re.sub(r"<[^>]+>", " ", str(meta.get(campo, {}).get("value", ""))))
    return " ".join(t.split())


def candidatas(respuesta):
    r = []
    paginas = respuesta.get("query", {}).get("pages", {}).values()
    for p in sorted(paginas, key=lambda p: p.get("index", 0)):
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        licencia = _texto(meta, "LicenseShortName")
        if (info.get("mime") not in ("image/jpeg", "image/png") or max(info.get("width", 0), info.get("height", 0)) < 800
                or not licencia_permitida(licencia)):
            continue
        r.append({"url": info.get("thumburl") or info["url"], "pagina": info["descriptionurl"],
                  "titulo": p["title"].removeprefix("File:"), "autor": _texto(meta, "Artist")[:120] or "autor desconocido",
                  "anio": _texto(meta, "DateTimeOriginal")[:40], "licencia": licencia})
    return r


def buscar(consulta):
    if consulta in _buscadas:
        return _buscadas[consulta]
    for n in range(5):
        time.sleep(1.5 + 8 * n)  # cortesía con un servicio gratuito
        d = pedir("GET", API, intentos=5, espera=5, params={
            "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 20,
            "gsrsearch": f"{consulta} filetype:bitmap", "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": 1600, "iiextmetadatafilter": "LicenseShortName|Artist|DateTimeOriginal", "maxlag": 5}).json()
        if "error" not in d:  # Commons avisa que está ocupado con un código 200
            _buscadas[consulta] = candidatas(d)
            return _buscadas[consulta]
        log.warning("Commons, intento %d: %s", n + 1, d["error"].get("code"))
    raise ErrorRed(f"Wikimedia Commons no respondió: {d['error'].get('info')}")


def elegir(consultas, usadas, buscar=buscar):
    """Primera foto sin usar. Si una consulta no da nada, la acorta palabra a palabra antes de pasar a la siguiente."""
    for consulta in consultas:
        palabras = consulta.split()
        for n in range(len(palabras), max(1, len(palabras) - 3), -1):
            for foto in buscar(" ".join(palabras[:n])):
                if foto["url"] not in usadas:
                    return foto
    return None


def descargar(foto):
    ruta = RAIZ / "cache" / (hashlib.sha256(foto["url"].encode()).hexdigest()[:20] + ".img")
    if not ruta.exists():
        ruta.parent.mkdir(exist_ok=True)
        ruta.write_bytes(pedir("GET", foto["url"], timeout=90).content)
    return ruta


def creditos(fotos):
    autores = dict.fromkeys(f"{f['autor']} ({f['licencia']})" for f in fotos if f["licencia"].lower().startswith("cc by"))
    if not fotos:
        return ""
    libre = ["archivo de dominio público"] if any(not f["licencia"].lower().startswith("cc by") for f in fotos) else []
    partes = [", ".join(autores)] * bool(autores) + libre
    return "Imágenes: " + " y ".join(partes) + ", vía Wikimedia Commons. Recortadas y viradas de color."
