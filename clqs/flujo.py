"""Las tres tareas programadas: preparar, publicar y semanal.

Estados de un episodio: en_revision -> aprobado -> parte_1_publicada -> terminado (o descartado).
El estado se guarda antes y después de cada subida: si la máquina se corta, no se publica dos veces.
"""
import hashlib
import json
import logging
import os
import re
import subprocess
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import median
from typing import Any, Callable

from . import animacion, datos, montaje, reporte as diario, telegram, turno
from .datos import CONFIG, ahora, horas_desde
from .red import ErrorRed, limpiar
from .redes import PublicacionDudosa, facebook, instagram, tiktok, youtube
from .validar import validar
from .votos import contar, elegir_rama

log = logging.getLogger("clqs")
SEO = {"youtube": "shorts", "instagram": "reels", "tiktok": "tiktok", "facebook": "reels"}
SIN_ID = ("en_curso", "dudoso")
POR_BUFFER = ("tiktok", "facebook")
AL_DIA = ("instagram",) + POR_BUFFER  # si fallan, sincronizar() las pone al día
MAX_FALLOS = 3  # después de tantos intentos se entrega el archivo
AVISO_IA = "Guion y voz hechos con ayuda de IA. Los dibujos animados son una recreación, no imágenes reales."


class SinVotos(RuntimeError):
    pass


def guardar_en_git(mensaje):
    """En GitHub Actions el disco se borra al terminar: cada cambio de datos se sube al repositorio."""
    if os.environ.get("CLQS_GIT") != "1":
        return

    def git(*a, **k):
        return subprocess.run(["git", *a], cwd=datos.RAIZ, check=True, capture_output=True, text=True, **k)
    git("add", "datos")
    if not git("status", "--porcelain", "datos").stdout:
        return
    git("commit", "-m", mensaje, "--", "datos")
    for intento in range(3):
        try:
            git("pull", "--rebase", "--autostash")
            git("push")
            return
        except subprocess.CalledProcessError as e:
            log.warning("git, intento %d: %s", intento + 1, e.stderr[-300:])
    raise RuntimeError("No se pudo guardar el estado en el repositorio")


@dataclass
class Servicios:
    """Todo lo que toca el exterior, reunido para poder sustituirlo en las pruebas."""
    bot: Any = telegram
    redes: dict = None
    renderizar: Callable = montaje.renderizar
    renderizar_largo: Callable = montaje.renderizar_largo
    unir: Callable = montaje.unir
    hoja: Callable = animacion.hoja
    persistir: Callable = guardar_en_git

    def __post_init__(self):
        if self.redes is None:
            todas = {"youtube": youtube, "instagram": instagram, "tiktok": tiktok, "facebook": facebook}
            self.redes = {r: todas[r] for r in CONFIG["redes"] if r not in POR_BUFFER or os.environ.get("BUFFER_API_KEY")}


def _guardar(s, estado, mensaje):
    datos.guardar_estado(estado)
    s.persistir(mensaje)


# ---------- Telegram ----------

def _reparos(id_):
    """Qué impide aprobar una historia sin la persona. Ignacio lo autorizó solo si la información se puede verificar."""
    ficha = datos.fichas()[id_]
    sitios = {f["url"].split("/")[2].removeprefix("www.") for f in ficha["fuentes"]}
    r = [] if len(sitios) >= 2 else ["no tiene al menos 2 fuentes de sitios distintos"]
    r += [f"el hecho {h['id']} no cita ninguna fuente" for h in ficha["hechos"] if not h["fuentes"]]
    return r + validar(datos.episodio(id_), ficha)[0]


def _mandar_a_revisar(s, id_, version):
    """Manda el guion con sus fuentes y devuelve el estado en que queda."""
    ep, ficha = datos.episodio(id_), datos.fichas()[id_]
    s.bot.enviar_foto(s.hoja(ep, ficha, datos.RAIZ / "salida" / f"{id_}.jpg"), f"Dibujos de «{ficha['titulo']}», en el orden del guion")
    hechos = {h["id"]: h for h in ficha["hechos"]}
    futuro = ficha.get("tipo") == "futuro"
    nombres = {"parte_1": "PARTE 1", "parte_2_real": f"PARTE 2, SI GANA {ficha['opcion_real']}" if futuro else "PARTE 2, LO QUE PASÓ",
               "parte_2_alternativa": "PARTE 2, LA OTRA OPCIÓN" if futuro else "PARTE 2, HIPOTÉTICA"}
    n = 0
    t = [f"Guion para revisar: {ficha['titulo']}", ""]
    for parte, nombre in nombres.items():
        t.append(nombre)
        for e in ep[parte]["escenas"]:
            n += 1
            t.append(f"{n}. {e['texto_subtitulo']} [{', '.join(e['hechos']) or 'imaginado'}]")
        t += ep[parte].get("cierre_votacion", []) + [""]
    t.append("HECHOS DE LA FICHA")
    t += [f"{h['id']}. {h['texto']} ({', '.join(h['fuentes'])})" for h in hechos.values()]
    t += ["", "PUNTOS EN DISPUTA"] + [f"· {d}" for d in ficha["disputas"]]
    t += ["", "FUENTES"] + [f"{f['id']}. {f['nombre']}: {f['url']}" for f in ficha["fuentes"]]
    s.bot.enviar("\n".join(t))
    auto = CONFIG["aprobacion"] == "automatica"
    reparos = _reparos(id_) if auto else []
    if auto and not reparos:
        s.bot.enviar(f"Lo aprobé: «{ficha['titulo']}» tiene {len(ficha['fuentes'])} fuentes verificables y se publicará en su turno.\n"
                     f"Si no la quieres, pulsa Descartar. Para cambiar algo, responde a este mensaje.\nID: {id_} · v{version}",
                     [("Descartar", f"no:{id_}:{version}")])
        return "aprobado"
    if reparos:
        s.bot.enviar("No la aprobé sola porque " + "; ".join(reparos[:5]) + ".")
    s.bot.enviar(f"¿Apruebas «{ficha['titulo']}»?\nPara pedir cambios en el texto o en un dibujo, responde a este mensaje y di "
                 f"el número de la escena.\nPulsa el botón una vez. Parecerá que no pasa nada, pero queda guardado: te confirmo en unas horas.\nID: {id_} · v{version}",
                 [("Aprobar", f"ok:{id_}:{version}"), ("Descartar", f"no:{id_}:{version}")])
    return "en_revision"


def _huella(id_):
    """Identifica el texto exacto que se mandó a revisar: si el guion cambia después, hay que aprobarlo otra vez."""
    return hashlib.sha256(json.dumps(datos.episodio(id_), sort_keys=True).encode()).hexdigest()[:12]


def _resumen(estado):
    por = {}
    for id_, e in estado["episodios"].items():
        por.setdefault(e["estado"], []).append(id_)
    return "\n".join(f"{k.replace('_', ' ')}: {', '.join(v)}" for k, v in por.items()) or "Todavía no hay episodios."


def _temas(estado):
    fichas, cola = datos.fichas(), estado.get("cola", [])
    t = ["Historias disponibles, en el orden en que saldrán:"] + [f"· {f['titulo']}" for f in disponibles(estado["episodios"], cola)]
    if cola:
        t += ["", "Pediste adelantar: " + "; ".join(fichas[i]["titulo"] for i in cola if i in fichas)]
    if ideas := estado.get("ideas"):
        t += ["", "Ideas por investigar:"] + [f"· {i['texto']}" for i in ideas]
    return "\n".join(t + ["", "Para adelantar una, escribe /tema y una palabra del título."])


def _llano(texto):
    sin = unicodedata.normalize("NFD", texto.lower())
    return re.findall(r"[a-z0-9]+", "".join(c for c in sin if not unicodedata.combining(c)))


def _adelantar(estado, texto):
    """Pone una historia ya verificada al frente. Nunca inventa una ficha nueva."""
    eps, fichas, buscadas = estado["episodios"], datos.fichas(), _llano(texto)
    posibles = {f["id"] for f in disponibles({})} | set(eps)
    halladas = [f for i, f in fichas.items() if i in posibles and buscadas and set(buscadas) <= set(_llano(f"{f['titulo']} {i}"))]
    if not halladas:
        return f"No tengo una historia verificada sobre «{texto}». Mira /temas, o escribe /idea {texto} para guardarla."
    if len(halladas) > 1:
        return "Encontré varias. Escribe /tema con una palabra más precisa:\n" + "\n".join(f"· {f['titulo']}" for f in halladas)
    f, e = halladas[0], eps.get(halladas[0]["id"])
    if e and e["estado"] == "descartado":
        return f"«{f['titulo']}» está descartada."
    if e and e["piezas"]:
        return f"«{f['titulo']}» ya se publicó o está en votación."
    estado["cola"] = [f["id"]] + [i for i in estado.get("cola", []) if i != f["id"]]
    if not e:
        cuando = ("Te mando el guion para aprobarlo en la próxima preparación, por la mañana." if datos.episodio(f["id"])
                  else "Falta escribir el guion: pídeselo a Claude en el proyecto.")
        return f"La siguiente será «{f['titulo']}». {cuando}"
    como = "ya está aprobado" if e["estado"] == "aprobado" else "ya lo tienes para revisar: falta que lo apruebes"
    return f"La siguiente será «{f['titulo']}». El guion {como}."


def atender_telegram(s, estado):
    """Aplica los botones y mensajes recibidos desde la última tarea."""
    acciones, desde = s.bot.leer(estado["telegram_offset"])
    eps = estado["episodios"]
    for a in acciones:
        if a["accion"] in ("aprobar", "descartar") and not a["version"]:  # lo escribió en vez de usar el botón
            abiertos = [i for i, x in eps.items() if x["estado"] == "en_revision"]
            if len(abiertos) != 1:
                s.bot.enviar(f"Hay {len(abiertos)} guiones por revisar. Usa el botón del guion que quieras {a['accion']}.")
                continue
            a = {**a, "id": abiertos[0], "version": eps[abiertos[0]]["version"]}
        e = eps.get(a.get("id"))
        try:
            if a["accion"] in ("aprobar", "descartar"):
                abierto = e and (e["estado"] == "en_revision" or (a["accion"] == "descartar" and e["estado"] == "aprobado" and not e["piezas"]))
                if not abierto or e["version"] != a["version"]:
                    s.bot.enviar(f"Ese botón de {a['id']} es de una versión anterior o ya usada. Usa el mensaje más reciente.")
                    continue
                e["estado"] = "aprobado" if a["accion"] == "aprobar" else "descartado"
                if e["estado"] == "descartado" and a["id"] in estado.get("cola", []):
                    estado["cola"].remove(a["id"])
                s.bot.enviar(f"{a['id']}: {e['estado']}.")
            elif a["accion"] == "corregir":
                if not e or e["estado"] not in ("en_revision", "aprobado", "por_corregir") or e["piezas"]:
                    s.bot.enviar(f"{a['id']} ya no se puede cambiar.")
                    continue
                e["estado"] = "por_corregir"
                e.setdefault("cambios", []).append(a["texto"])
                s.bot.enviar(f"Anotado para «{datos.fichas()[a['id']]['titulo']}»: {a['texto']}\nNo se publica hasta corregirlo. "
                             "Avísale a Claude en el proyecto y te mandaré la nueva versión aquí.")
            elif a["accion"] == "tiktok":
                abiertos = [x for x in eps.values() if x["estado"] == "parte_1_publicada"]
                if abiertos:
                    abiertos[-1]["tiktok"] = {"A": a["A"], "B": a["B"]}
                    s.bot.enviar(f"Votos de TikTok anotados en la historia más nueva: A {a['A']}, B {a['B']}.")
                else:
                    s.bot.enviar("No hay ninguna votación abierta.")
            elif a["accion"] == "estado":
                s.bot.enviar(_resumen(estado))
            elif a["accion"] == "temas":
                s.bot.enviar(_temas(estado))
            elif a["accion"] == "tema":
                s.bot.enviar(_adelantar(estado, a["texto"]))
            elif a["accion"] == "idea":
                estado.setdefault("ideas", []).append({"texto": a["texto"], "fecha": ahora()})
                s.bot.enviar(f"Idea guardada: {a['texto']}.\nNo la produzco todavía: primero hay que investigarla con al menos 2 fuentes. "
                             "Pídesela a Claude en el proyecto.")
            else:
                s.bot.enviar(telegram.AYUDA)
        except ErrorRed as err:
            s.bot.enviar(f"No pude aplicar el cambio en {a.get('id')}: {limpiar(str(err))[:500]}\nSigue la versión anterior.")
    if desde != estado["telegram_offset"]:
        estado["telegram_offset"] = desde
        _guardar(s, estado, "Telegram: órdenes aplicadas")


def atender(s):
    """Solo aplica lo pendiente en Telegram: ni escribe guiones nuevos ni publica."""
    atender_telegram(s, datos.leer_estado())


# ---------- Preparar ----------

def disponibles(usadas, cola=()):
    """Fichas verificadas que aún no se usan, primero las pedidas. Las que están en pausa o sin segunda fuente no se producen."""
    r = [f for f in datos.fichas().values() if f["id"] not in usadas and f["estado"] == "pendiente_revision_humana"]
    return sorted(r, key=lambda f: _turno(cola, f["id"]))


def _turno(cola, id_):
    return cola.index(id_) if id_ in cola else len(cola)


def preparar(s):
    _preparar(s)
    turno.anotar("preparar")
    s.persistir("Tarea hecha: preparar")


def _preparar(s):
    estado = datos.leer_estado()
    atender_telegram(s, estado)
    eps = estado["episodios"]
    for id_, e in eps.items():
        if e["estado"] in ("en_revision", "aprobado", "por_corregir") and not e["piezas"] and e.get("huella") != _huella(id_):
            e.update(estado="en_revision", version=e["version"] + 1, huella=_huella(id_))
            e.pop("cambios", None)
            e["estado"] = _mandar_a_revisar(s, id_, e["version"])
            _guardar(s, estado, f"Guion corregido para revisar: {id_}")
    reserva = sum(e["estado"] in ("en_revision", "aprobado") for e in eps.values())
    cola = estado.get("cola", [])
    libres = [f for f in disponibles(eps, cola) if datos.episodio(f["id"])]  # los guiones los escribe Claude, por adelantado
    pedidas = sum(f["id"] in cola for f in libres)  # lo que pidió la persona se manda aunque la reserva esté llena
    for ficha in libres[:max(pedidas, CONFIG["reserva_aprobados"] - reserva)]:
        id_ = ficha["id"]
        eps[id_] = {"estado": _mandar_a_revisar(s, id_, 1), "version": 1, "creado": ahora(), "piezas": [], "huella": _huella(id_)}
        _guardar(s, estado, f"Guion listo para revisar: {id_}")
    quedan = sum(f["id"] not in eps for f in libres) + sum(e["estado"] in ("en_revision", "aprobado") for e in eps.values())
    if quedan <= 2:
        s.bot.enviar(f"Quedan {quedan} historias escritas sin publicar. Pídele a Claude en el proyecto que escriba más historias.")


# ---------- Publicar ----------

def copia(ep, ficha, pieza, red, enlace):
    """Título y texto que acompañan al video en cada red."""
    seo, futuro = ep["seo_y_copy"], ficha.get("tipo") == "futuro"
    propio = seo[SEO[red]]
    if pieza["parte"] == "parte_1":
        titulo, lineas = seo["titulo_parte_1"], [propio["descripcion"]]
    else:
        titulo = seo["titulo_parte_2"]
        lineas = [f"{titulo}. Segunda parte de «{seo['titulo_parte_1']}», según lo que votó la audiencia."]
        if pieza["parte"] == "parte_2_alternativa" and not futuro:
            lineas.append("Incluye un escenario hipotético, señalado en pantalla, y termina con lo que pasó de verdad.")
        if enlace:
            lineas.append(f"Parte 1: {enlace}")
    if futuro:
        lineas.append("Es un escenario posible, basado en estudios publicados: no es una predicción.")
    if red == "youtube":
        lineas.append("Fuentes:\n" + "\n".join(f"{f['nombre']}: {f['url']}" for f in ficha["fuentes"]))
    lineas.append(AVISO_IA)
    lineas.append(" ".join(propio["hashtags"]))
    return {"titulo": titulo, "descripcion": "\n\n".join(x.strip() for x in lineas),
            "etiquetas": [h.lstrip("#") for h in propio["hashtags"]]}


def _publicada(pieza):
    return any(v != "en_curso" for v in pieza["ids"].values())


def _entregada(red, p):
    """De lo pendiente fuera de YouTube se ocupa sincronizar(), sin gastar el turno de un video nuevo."""
    return red in AL_DIA and p["telegram"]


def _incompleta(s, e):
    """Pieza que quedó a medias: se reintenta una vez, o siempre si no salió en ninguna red."""
    if not e["piezas"] or e["estado"] == "descartado":
        return None
    p = e["piezas"][-1]
    faltan = [r for r in s.redes if p["ids"].get(r) in (None, "en_curso") and not _entregada(r, p)] or not p["telegram"]
    return p if faltan and (not _publicada(p) or (p.get("intentos", 1) < 2 and horas_desde(p["fecha"]) < CONFIG["horas_votacion"])) else None


def votos_abiertos(s):
    """Lo que se lee ahora mismo en cada red, sin publicar nada."""
    r = []
    for id_, e in datos.leer_estado()["episodios"].items():
        if e["estado"] != "parte_1_publicada":
            continue
        for red, v in e["piezas"][0]["ids"].items():
            leer = getattr(s.redes.get(red), "comentarios", None)
            if v in SIN_ID or not leer:
                continue
            c = leer(v)
            total, votos = getattr(s.redes[red], "total_comentarios", None), contar(c)
            r.append(f"{id_}, {red}: {len(c)} comentarios leídos{f' de {total(v)}' if total else ''}, A {votos['A']}, B {votos['B']}")
    return r


def _votos(s, e):
    p, comentarios, fallos, leidas = e["piezas"][0], [], [], 0
    for red, id_ in p["ids"].items():
        if id_ in SIN_ID or not getattr(s.redes.get(red), "comentarios", None):
            continue
        try:
            comentarios += s.redes[red].comentarios(id_)
            leidas += 1
        except ErrorRed as err:
            fallos.append(f"{red}: {limpiar(str(err))[:300]}")
    if fallos and not leidas:
        raise SinVotos("No pude leer comentarios en ninguna red, así que no publico la parte 2.\n" + "\n".join(fallos))
    if fallos:
        s.bot.enviar("Cuento los votos sin una de las redes. " + "\n".join(fallos))
    votos = contar(comentarios)
    for letra, n in e.get("tiktok", {}).items():
        votos[letra] += n
    return votos


def publicar(s):
    """Publica un solo video: primero lo que quedó a medias, luego la votación más antigua que ya cerró y, si no hay, otra historia."""
    try:
        sincronizar(s)
    except Exception as e:  # lo pendiente de TikTok nunca frena el video de hoy
        s.bot.enviar(f"No pude poner las redes al día: {limpiar(repr(e))[:300]}")
    if not _publicar(s):
        return
    turno.anotar("publicar")
    s.persistir("Tarea hecha: publicar")


def _publicar(s):
    estado = datos.leer_estado()
    atender_telegram(s, estado)
    eps = estado["episodios"]
    for id_, e in eps.items():
        if p := _incompleta(s, e):
            return _publicar_pieza(s, estado, id_, p)
    abiertas = 0
    for id_, e in sorted(eps.items(), key=lambda x: x[1]["piezas"][0]["fecha"] if x[1]["piezas"] else ""):
        if e["estado"] == "parte_1_publicada":
            if horas_desde(e["piezas"][0]["fecha"]) < CONFIG["horas_votacion"]:
                abiertas += 1
                continue
            votos = _votos(s, e)
            parte, apertura = elegir_rama(votos, datos.fichas()[id_]["opcion_real"])
            p = {"parte": parte, "apertura": apertura, "votos": {"A": votos["A"], "B": votos["B"]}}
            return _publicar_pieza(s, estado, id_, _nueva(e, p))
    for id_, e in sorted(eps.items(), key=lambda x: _turno(estado.get("cola", []), x[0])):
        if e["estado"] == "aprobado" and e.get("huella") == _huella(id_):
            return _publicar_pieza(s, estado, id_, _nueva(e, {"parte": "parte_1"}))
    s.bot.enviar("No publico nada ahora: no hay ningún guion aprobado"
                 + (f" y {abiertas} votaciones siguen abiertas" if abiertas else "") + ". Revisa los mensajes con el botón Aprobar.")
    return False


def _nueva(e, pieza):
    e["piezas"].append({**pieza, "fecha": ahora(), "ids": {}, "telegram": False})
    return e["piezas"][-1]


def _enlace(e, p, red):
    """La parte 1 en YouTube, para acompañar la parte 2."""
    yt = e["piezas"][0]["ids"].get("youtube")
    return f"https://youtu.be/{yt}" if yt and yt not in SIN_ID and p["parte"] != "parte_1" and red not in POR_BUFFER else None


def _subir(s, estado, id_, p, red, video, c):
    """Sube el video a una red, guarda cómo quedó y devuelve la línea para el resumen."""
    p["ids"][red] = "en_curso"
    _guardar(s, estado, f"{id_} {p['parte']}: subiendo a {red}")
    try:
        p["ids"][red] = s.redes[red].subir(video, c["titulo"], c["descripcion"], c["etiquetas"])
        r = f"{red}: publicado"
    except PublicacionDudosa as err:
        p["ids"][red] = "dudoso"
        r = f"{red}: {err}. No lo repito para no duplicarlo: revísalo y, si falta, súbelo a mano."
    except (ErrorRed, KeyError, ValueError) as err:
        del p["ids"][red]
        r = f"{red}: falló, {limpiar(repr(err))[:300]}. "
        if red in AL_DIA:
            p[f"fallos_{red}"] = p.get(f"fallos_{red}", 0) + 1
            r += "No lo subas a mano: lo reintento solo." if p[f"fallos_{red}"] < MAX_FALLOS else "Ya no insisto: súbelo a mano."
        else:
            r += "Para reintentar hoy, vuelve a lanzar la tarea Publicar."
    log.warning("%s %s, %s", id_, p["parte"], r)
    _guardar(s, estado, f"{id_} {p['parte']}: {red} {'listo' if red in p['ids'] else 'falló'}")
    return r


def sincronizar(s, maximo=None):
    """Sube a Instagram, TikTok y Facebook, en orden, lo que ya salió en otra red y falta ahí. Devuelve False si algo no salió."""
    estado, fichas = datos.leer_estado(), datos.fichas()
    redes, caidas = [r for r in AL_DIA if r in s.redes], set()

    def pendientes(p):
        return [r for r in redes if r not in p["ids"] and r not in caidas and p.get(f"fallos_{r}", 0) < MAX_FALLOS]
    faltan = sorted(((p["fecha"], id_, p) for id_, e in estado["episodios"].items() for p in e["piezas"]
                     if _publicada(p) and pendientes(p)), key=lambda x: x[0])
    for _, id_, p in faltan[:maximo]:
        if not pendientes(p):
            continue
        ep, ficha = datos.episodio(id_), fichas[id_]
        video, resultado, entregar = datos.RAIZ / "salida" / f"{id_}-{p['parte']}.mp4", [], False
        if not video.exists():
            s.renderizar(ep, ficha, p, video)
        for red in pendientes(p):
            resultado.append(_subir(s, estado, id_, p, red, video, copia(ep, ficha, p, red, _enlace(estado["episodios"][id_], p, red))))
            if p["ids"].get(red, "dudoso") in SIN_ID:
                caidas.add(red)  # con esa red no se insiste en esta tarea
                entregar |= p.get(f"fallos_{red}", 0) >= MAX_FALLOS
        s.bot.enviar(f"{ficha['titulo']}, {p['parte'].replace('_', ' ')}\n" + "\n".join(resultado))
        if entregar:
            c = copia(ep, ficha, p, "tiktok", None)
            s.bot.enviar_video(video, "Video para subir a mano donde faltó. Activa la etiqueta de contenido generado por IA.")
            s.bot.enviar(f"{c['titulo']}\n\n{c['descripcion']}")
    return not caidas


def _publicar_pieza(s, estado, id_, p):
    e, ep, ficha = estado["episodios"][id_], datos.episodio(id_), datos.fichas()[id_]
    for red, v in p["ids"].items():
        if v == "en_curso":  # la tarea anterior se cortó en plena subida
            p["ids"][red] = "dudoso"
            s.bot.enviar(f"La subida anterior a {red} se cortó y no sé si salió. No la repito: revísalo y, si falta, súbelo a mano.")
    p["intentos"] = p.get("intentos", 0) + 1
    video = datos.RAIZ / "salida" / f"{id_}-{p['parte']}.mp4"
    p["duracion"] = round(s.renderizar(ep, ficha, p, video), 1)
    if not _publicada(p):
        p["fecha"] = ahora()
    resultado = []
    for red, modulo in s.redes.items():
        if red in p["ids"] or _entregada(red, p):
            continue
        resultado.append(_subir(s, estado, id_, p, red, video, copia(ep, ficha, p, red, _enlace(e, p, red))))
    if _publicada(p):
        e["estado"] = "parte_1_publicada" if p["parte"] == "parte_1" else "terminado"
        if id_ in estado.get("cola", []):
            estado["cola"].remove(id_)
        if p["ids"].get("tiktok", "dudoso") not in SIN_ID:
            p["telegram"] = True  # ya salió en TikTok: no hace falta mandar el archivo
        if p.get("fallos_tiktok"):
            p["telegram"] = True  # sincronizar() lo reintenta: mandar el archivo ahora invitaría a duplicarlo
        if not p["telegram"]:
            c = copia(ep, ficha, p, "tiktok", None)
            try:
                s.bot.enviar_video(video, "Video para subir a mano a TikTok, si no salió. Activa la etiqueta de contenido generado por IA.")
                s.bot.enviar(f"{c['titulo']}\n\n{c['descripcion']}")
                p["telegram"] = True
            except ErrorRed as err:
                resultado.append(f"No pude enviarte el archivo para TikTok: {limpiar(str(err))[:200]}")
    _guardar(s, estado, f"{id_} {p['parte']}: resultado")
    extra = f"\nVotos: A {p['votos']['A']}, B {p['votos']['B']}." if "votos" in p else ""
    s.bot.enviar(f"{ficha['titulo']}, {p['parte'].replace('_', ' ')}{extra}\n" + "\n".join(resultado))
    return True


# ---------- Semanal ----------

def semanal(s):
    """Tres indicadores por video: tiempo medio visto, porcentaje visto y seguidores ganados."""
    estado = datos.leer_estado()
    hoy, lineas, registro = date.today(), ["Resumen semanal, videos de los últimos 28 días"], {}
    piezas = [(id_, p) for id_, e in estado["episodios"].items() for p in e["piezas"] if horas_desde(p["fecha"]) < 28 * 24]
    for red, modulo in s.redes.items():
        ids = {p["ids"][red]: (id_, p) for id_, p in piezas if p["ids"].get(red, "dudoso") not in SIN_ID}
        if not ids or not getattr(modulo, "metricas", None):
            continue
        lineas += ["", red.upper()]
        try:
            m = modulo.metricas(list(ids), str(hoy - timedelta(days=28)), str(hoy))
        except ErrorRed as err:
            lineas.append(f"Sin datos: {limpiar(str(err))[:300]}")
            continue
        vistos = []
        for v, (id_, p) in ids.items():
            if not (x := m.get(v)):
                lineas.append(f"{id_}, {p['parte'].replace('_', ' ')}: todavía sin datos")
                continue
            pct = x.get("porcentaje") or (100 * x["segundos"] / p["duracion"] if x.get("segundos") and p.get("duracion") else None)
            vistos.append((x.get("segundos") or 0, pct or 0, x.get("seguidores")))
            registro[f"{red}:{v}"] = {"episodio": id_, "parte": p["parte"], "duracion": p.get("duracion"), **x}
            lineas.append(f"{id_}, {p['parte'].replace('_', ' ')}: {x['vistas']} vistas, {x['segundos']} s de media"
                          + (f", {pct:.0f} % visto" if pct else "")
                          + (f", {x['seguidores']} seguidores" if x.get("seguidores") is not None else ""))
        if len(vistos) > 1:
            nuevos = [n for *_, n in vistos if n is not None]
            lineas.append(f"Mediana: {median(x[0] for x in vistos):.0f} s, {median(x[1] for x in vistos):.0f} % visto"
                          + (f", {median(nuevos):.0f} seguidores" if nuevos else ""))
    listas = len(_para_compilar(estado))
    if listas >= MINIMO_LARGO:
        lineas += ["", f"Hay {listas} sagas listas para un video largo: lanza la tarea Compilar en GitHub."]
    historial = datos.leer("datos/metricas.json", {})
    historial[str(hoy)] = registro
    datos.guardar("datos/metricas.json", historial)
    s.persistir(f"Métricas {hoy}")
    s.bot.enviar("\n".join(lineas))


def reporte(s):
    """Reporte diario de seguidores, likes y compartidos."""
    diario.reporte(s, SIN_ID)


# ---------- YouTube largo ----------

MINIMO_LARGO, MAXIMO_LARGO = 4, 8


def _para_compilar(estado):
    return [id_ for id_, e in estado["episodios"].items() if e["estado"] == "terminado" and len(e["piezas"]) > 1 and not e.get("compilado")]


def capitulos(sagas):
    """Marcas de tiempo para la descripción. sagas: [(título, segundos)]."""
    r, t = [], 0.0
    for titulo, dur in sagas:
        h, m, seg = int(t) // 3600, int(t) // 60 % 60, int(t) % 60
        r.append((f"{h}:{m:02}" if h else f"{m}") + f":{seg:02} {titulo}")
        t += dur
    return "\n".join(r)


def compilar(s):
    """Une de 4 a 8 sagas en un video horizontal y lo sube en privado, para revisarlo antes de publicarlo."""
    estado, fichas = datos.leer_estado(), datos.fichas()
    ids = _para_compilar(estado)[:MAXIMO_LARGO]
    if len(ids) < MINIMO_LARGO:
        return s.bot.enviar(f"Faltan {MINIMO_LARGO - len(ids)} sagas terminadas para un video largo.")
    videos, sagas = [], []
    for n, id_ in enumerate(ids, 1):
        videos.append(datos.RAIZ / "salida" / f"largo-{id_}.mp4")
        dur = s.renderizar_largo(datos.episodio(id_), fichas[id_], estado["episodios"][id_]["piezas"][1], videos[-1], n)
        sagas.append((fichas[id_]["titulo"], dur))
    final = datos.RAIZ / "salida" / "largo.mp4"
    total = s.unir(videos, final)
    fuentes = dict.fromkeys(f"{f['nombre']}: {f['url']}" for id_ in ids for f in fichas[id_]["fuentes"])
    descripcion = "\n\n".join([
        f"{len(ids)} decisiones de la historia de Chile, contadas con lo que se sabía en ese momento. Incluye lo que pasó y la opción que no ocurrió, "
        "señalada en pantalla como escenario hipotético.", capitulos(sagas), "Fuentes:\n" + "\n".join(fuentes),
        AVISO_IA])
    video_id = s.redes["youtube"].subir(final, f"{len(ids)} decisiones que cambiaron la historia de Chile", descripcion,
                                        ["historia de chile", "chile", "historia real"], privacidad="private")
    for id_ in ids:
        estado["episodios"][id_]["compilado"] = video_id
    _guardar(s, estado, f"Video largo con {len(ids)} sagas")
    s.bot.enviar(f"Video largo listo, {total / 60:.0f} minutos, subido en privado. Ponle título propio y miniatura, y publícalo cuando quieras: "
                 f"https://studio.youtube.com/video/{video_id}/edit")
