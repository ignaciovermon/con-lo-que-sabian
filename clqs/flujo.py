"""Las tres tareas programadas: preparar, publicar y semanal.

Estados de un episodio: en_revision -> aprobado -> parte_1_publicada -> terminado (o descartado).
El estado se guarda antes y después de cada subida: si la máquina se corta, no se publica dos veces.
"""
import logging
import os
import subprocess
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import median
from typing import Any, Callable

from . import datos, guion, imagenes, montaje, telegram
from .datos import CONFIG, ahora, horas_desde
from .guion import GuionInvalido
from .red import ErrorRed, limpiar
from .redes import PublicacionDudosa, instagram, youtube
from .votos import contar, elegir_rama

log = logging.getLogger("clqs")
SEO = {"youtube": "shorts", "instagram": "reels", "tiktok": "tiktok"}
SIN_ID = ("en_curso", "dudoso")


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
    escribir: Callable = guion.escribir
    renderizar: Callable = montaje.renderizar
    renderizar_largo: Callable = montaje.renderizar_largo
    unir: Callable = montaje.unir
    buscador: Callable = imagenes.buscador
    descargar: Callable = imagenes.descargar
    hoja: Callable = montaje.hoja_contacto
    persistir: Callable = guardar_en_git

    def __post_init__(self):
        if self.redes is None:
            todas = {"youtube": youtube, "instagram": instagram}
            self.redes = {r: todas[r] for r in CONFIG["redes"]}


def _guardar(s, estado, mensaje):
    datos.guardar_estado(estado)
    s.persistir(mensaje)


# ---------- Telegram ----------

def _claves(ep):
    """Orden de las fotos en la hoja de contacto: el número que se usa en /imagen."""
    return [f"{p}:{i}" for p in ("parte_1", "parte_2_real", "parte_2_alternativa") for i in range(1, len(ep[p]["escenas"]) + 1)]


def _buscar_fotos(s, ep, ficha):
    """Una foto por escena. No se repiten dentro de un video, pero sí entre partes: son videos distintos."""
    fotos, elegir, respaldo = {}, s.buscador(ficha), ficha["consultas_imagen"]
    for parte in ("parte_1", "parte_2_real", "parte_2_alternativa"):
        usadas, propias = set(), {}
        escenas = {f"{parte}:{i}": e["consulta_imagen_dominio_publico"] for i, e in enumerate(ep[parte]["escenas"], 1)}
        for n, (clave, propia) in enumerate(sorted(escenas.items(), key=lambda x: not x[1])):  # primero las que piden algo concreto
            giro = n % len(respaldo)
            consultas = ([propia] if propia else []) + respaldo[giro:] + respaldo[:giro]
            foto = elegir(consultas, usadas)
            while foto:  # se queda con la primera que de verdad se pueda bajar
                usadas.add(foto["url"])
                try:
                    s.descargar(foto)
                    break
                except ErrorRed as e:
                    log.warning("Descarto una foto que no baja: %s", str(e)[:160])
                    foto = elegir(consultas, usadas)
            if foto:
                propias[clave] = foto
            elif propias:  # se acabaron: repite una de la misma parte
                propias[clave] = list(propias.values())[n % len(propias)]
        fotos |= propias
    return {c: fotos[c] for c in _claves(ep) if c in fotos}


def fotos(s, id_):
    """Busca y guarda las fotos de un episodio ya escrito."""
    r = _buscar_fotos(s, datos.episodio(id_), datos.fichas()[id_])
    datos.guardar(f"datos/imagenes/{id_}.json", r)
    return r


def _mandar_a_revisar(s, id_, version):
    ep, ficha = datos.episodio(id_), datos.fichas()[id_]
    fotos = datos.leer(f"datos/imagenes/{id_}.json", {})
    claves = _claves(ep)
    s.bot.enviar_foto(s.hoja(claves, fotos, datos.RAIZ / "salida" / f"{id_}.jpg"), f"Fotos de «{ficha['titulo']}»")
    hechos = {h["id"]: h for h in ficha["hechos"]}
    nombres = {"parte_1": "PARTE 1", "parte_2_real": "PARTE 2, LO QUE PASÓ", "parte_2_alternativa": "PARTE 2, HIPOTÉTICA"}
    t = [f"Guion para revisar: {ficha['titulo']}", ""]
    for parte, nombre in nombres.items():
        t.append(nombre)
        for i, e in enumerate(ep[parte]["escenas"], 1):
            t.append(f"{claves.index(f'{parte}:{i}') + 1}. {e['texto_subtitulo']} [{', '.join(e['hechos']) or 'imaginado'}]")
            if foto := fotos.get(f"{parte}:{i}"):
                t.append(f"    Foto: {foto['titulo'][:80]}")
        t += ep[parte].get("cierre_votacion", []) + [""]
    t.append("HECHOS DE LA FICHA")
    t += [f"{h['id']}. {h['texto']} ({', '.join(h['fuentes'])})" for h in hechos.values()]
    t += ["", "PUNTOS EN DISPUTA"] + [f"· {d}" for d in ficha["disputas"]]
    t += ["", "FUENTES"] + [f"{f['id']}. {f['nombre']}: {f['url']}" for f in ficha["fuentes"]]
    s.bot.enviar("\n".join(t))
    s.bot.enviar(f"¿Apruebas «{ficha['titulo']}»?\nPara pedir cambios, responde a este mensaje. Para cambiar una foto, responde "
                 f"/imagen NÚMERO y qué buscar.\nID: {id_} · v{version}",
                 [("Aprobar", f"ok:{id_}:{version}"), ("Descartar", f"no:{id_}:{version}")])


def _resumen(estado):
    por = {}
    for id_, e in estado["episodios"].items():
        por.setdefault(e["estado"], []).append(id_)
    return "\n".join(f"{k.replace('_', ' ')}: {', '.join(v)}" for k, v in por.items()) or "Todavía no hay episodios."


def atender_telegram(s, estado):
    """Aplica los botones y mensajes recibidos desde la última tarea."""
    acciones, desde = s.bot.leer(estado["telegram_offset"])
    eps = estado["episodios"]
    for a in acciones:
        e = eps.get(a.get("id"))
        try:
            if a["accion"] in ("aprobar", "descartar"):
                if not e or e["estado"] != "en_revision" or e["version"] != a["version"]:
                    s.bot.enviar(f"Ese botón de {a['id']} es de una versión anterior o ya usada. Usa el mensaje más reciente.")
                    continue
                e["estado"] = "aprobado" if a["accion"] == "aprobar" else "descartado"
                s.bot.enviar(f"{a['id']}: {e['estado']}.")
            elif a["accion"] in ("corregir", "imagen"):
                if not e or e["estado"] not in ("en_revision", "aprobado") or e["piezas"]:
                    s.bot.enviar(f"{a['id']} ya no se puede cambiar.")
                    continue
                _cambiar(s, a, e)
            elif a["accion"] == "tiktok":
                abiertos = [x for x in eps.values() if x["estado"] == "parte_1_publicada"]
                if abiertos:
                    abiertos[-1]["tiktok"] = {"A": a["A"], "B": a["B"]}
                    s.bot.enviar(f"Votos de TikTok anotados: A {a['A']}, B {a['B']}.")
                else:
                    s.bot.enviar("No hay ninguna votación abierta.")
            elif a["accion"] == "estado":
                s.bot.enviar(_resumen(estado))
            else:
                s.bot.enviar(telegram.AYUDA)
        except (GuionInvalido, ErrorRed) as err:
            s.bot.enviar(f"No pude aplicar el cambio en {a.get('id')}: {limpiar(str(err))[:500]}\nSigue la versión anterior.")
    if desde != estado["telegram_offset"]:
        estado["telegram_offset"] = desde
        _guardar(s, estado, "Telegram: órdenes aplicadas")


def _cambiar(s, a, e):
    id_, ficha = a["id"], datos.fichas()[a["id"]]
    ep, ruta = datos.episodio(id_), f"datos/imagenes/{id_}.json"
    if a["accion"] == "corregir":
        ep = s.escribir(ficha, a["texto"], ep)
        fotos = _buscar_fotos(s, ep, ficha)
        datos.guardar(f"datos/episodios/{id_}.json", ep)
    else:
        claves, fotos = _claves(ep), datos.leer(ruta, {})
        if not 1 <= a["n"] <= len(claves):
            return s.bot.enviar(f"La foto {a['n']} no existe: van de 1 a {len(claves)}.")
        foto = s.buscador({})([a["consulta"]], {f["url"] for f in fotos.values()})
        if not foto:
            return s.bot.enviar(f"No encontré fotos libres para «{a['consulta']}». Prueba en inglés y con menos palabras.")
        fotos[claves[a["n"] - 1]] = foto
    datos.guardar(ruta, fotos)
    e["version"] += 1
    e["estado"] = "en_revision"
    _mandar_a_revisar(s, id_, e["version"])


# ---------- Preparar ----------

def disponibles(usadas):
    """Fichas verificadas que aún no se usan. Las que están en pausa o sin segunda fuente no se producen."""
    return [f for f in datos.fichas().values() if f["id"] not in usadas and f["estado"] == "pendiente_revision_humana"]


def preparar(s):
    estado = datos.leer_estado()
    atender_telegram(s, estado)
    eps = estado["episodios"]
    reserva = sum(e["estado"] in ("en_revision", "aprobado") for e in eps.values())
    libres = disponibles(eps)
    for ficha in libres[:max(0, CONFIG["reserva_aprobados"] - reserva)]:
        id_ = ficha["id"]
        try:
            ep = datos.episodio(id_)  # existe si ayer falló la búsqueda de fotos
            if not ep:
                ep = s.escribir(ficha)
                datos.guardar(f"datos/episodios/{id_}.json", ep)
            fotos(s, id_)
        except (GuionInvalido, ErrorRed) as e:
            log.error("%s: %s", id_, e)
            s.bot.enviar(f"No pude preparar {id_}: {limpiar(str(e))[:600]}\nLo intento de nuevo mañana.")
            s.persistir(f"Guion a medias: {id_}")
            continue
        _mandar_a_revisar(s, id_, 1)
        eps[id_] = {"estado": "en_revision", "version": 1, "creado": ahora(), "piezas": []}
        _guardar(s, estado, f"Guion listo para revisar: {id_}")
    if len(libres) <= 5:
        s.bot.enviar(f"Quedan {len(libres)} sucesos sin usar en datos/sucesos.json. Hay que investigar más fichas.")


# ---------- Publicar ----------

def copia(ep, ficha, pieza, red, fotos, enlace):
    """Título y texto que acompañan al video en cada red."""
    seo = ep["seo_y_copy"]
    propio = seo[SEO[red]]
    if pieza["parte"] == "parte_1":
        titulo, lineas = seo["titulo_parte_1"], [propio["descripcion"]]
    else:
        titulo = seo["titulo_parte_2"]
        lineas = [f"{titulo}. Segunda parte de «{seo['titulo_parte_1']}», según lo que votó la audiencia."]
        if pieza["parte"] == "parte_2_alternativa":
            lineas.append("Incluye un escenario hipotético, señalado en pantalla, y termina con lo que pasó de verdad.")
        if enlace:
            lineas.append(f"Parte 1: {enlace}")
    if red == "youtube":
        lineas.append("Fuentes:\n" + "\n".join(f"{f['nombre']}: {f['url']}" for f in ficha["fuentes"]))
    lineas.append("Narración generada con IA. " + imagenes.creditos(
        [f for c, f in fotos.items() if c.startswith(pieza["parte"] + ":")]))
    lineas.append(" ".join(propio["hashtags"]))
    return {"titulo": titulo, "descripcion": "\n\n".join(x.strip() for x in lineas),
            "etiquetas": [h.lstrip("#") for h in propio["hashtags"]]}


def _publicada(pieza):
    return any(v != "en_curso" for v in pieza["ids"].values())


def _incompleta(s, e):
    """Pieza que quedó a medias: se reintenta el mismo día, o siempre si no salió en ninguna red."""
    if not e["piezas"] or e["estado"] == "descartado":
        return None
    p = e["piezas"][-1]
    faltan = [r for r in s.redes if p["ids"].get(r) in (None, "en_curso")] or not p["telegram"]
    return p if faltan and (not _publicada(p) or horas_desde(p["fecha"]) < CONFIG["horas_votacion"]) else None


def _votos(s, e):
    p, comentarios, fallos, leidas = e["piezas"][0], [], [], 0
    for red, id_ in p["ids"].items():
        if id_ in SIN_ID or red not in s.redes:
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
    estado = datos.leer_estado()
    atender_telegram(s, estado)
    eps = estado["episodios"]
    for id_, e in eps.items():
        if p := _incompleta(s, e):
            return _publicar_pieza(s, estado, id_, p)
    for id_, e in eps.items():
        if e["estado"] == "parte_1_publicada":
            falta = CONFIG["horas_votacion"] - horas_desde(e["piezas"][0]["fecha"])
            if falta > 0:
                return s.bot.enviar(f"La votación de {id_} sigue abierta {falta:.0f} horas más. Hoy no toca publicar todavía.")
            votos = _votos(s, e)
            parte, apertura, pct = elegir_rama(votos, datos.fichas()[id_]["opcion_real"])
            p = {"parte": parte, "apertura": apertura, "pct": pct, "votos": {"A": votos["A"], "B": votos["B"]}}
            return _publicar_pieza(s, estado, id_, _nueva(e, p))
    for id_, e in eps.items():
        if e["estado"] == "aprobado":
            return _publicar_pieza(s, estado, id_, _nueva(e, {"parte": "parte_1"}))
    s.bot.enviar("Hoy no publico nada: no hay ningún guion aprobado. Revisa los mensajes con el botón Aprobar.")


def _nueva(e, pieza):
    e["piezas"].append({**pieza, "fecha": ahora(), "ids": {}, "telegram": False})
    return e["piezas"][-1]


def _publicar_pieza(s, estado, id_, p):
    e, ep, ficha = estado["episodios"][id_], datos.episodio(id_), datos.fichas()[id_]
    fotos = datos.leer(f"datos/imagenes/{id_}.json", {})
    for red, v in p["ids"].items():
        if v == "en_curso":  # la tarea anterior se cortó en plena subida
            p["ids"][red] = "dudoso"
            s.bot.enviar(f"La subida anterior a {red} se cortó y no sé si salió. No la repito: revísalo y, si falta, súbelo a mano.")
    video = datos.RAIZ / "salida" / f"{id_}-{p['parte']}.mp4"
    p["duracion"] = round(s.renderizar(ep, ficha, p, fotos, video), 1)
    yt = e["piezas"][0]["ids"].get("youtube")
    enlace = f"https://youtu.be/{yt}" if yt and yt not in SIN_ID and p["parte"] != "parte_1" else None
    if not _publicada(p):
        p["fecha"] = ahora()
    resultado = []
    for red, modulo in s.redes.items():
        if red in p["ids"]:
            continue
        c = copia(ep, ficha, p, red, fotos, enlace)
        p["ids"][red] = "en_curso"
        _guardar(s, estado, f"{id_} {p['parte']}: subiendo a {red}")
        try:
            p["ids"][red] = modulo.subir(video, c["titulo"], c["descripcion"], c["etiquetas"])
            resultado.append(f"{red}: publicado")
        except PublicacionDudosa as err:
            p["ids"][red] = "dudoso"
            resultado.append(f"{red}: {err}. No lo repito para no duplicarlo: revísalo y, si falta, súbelo a mano.")
        except (ErrorRed, KeyError, ValueError) as err:
            del p["ids"][red]
            resultado.append(f"{red}: falló, {limpiar(repr(err))[:300]}. Para reintentar hoy, vuelve a lanzar la tarea Publicar.")
        _guardar(s, estado, f"{id_} {p['parte']}: {red} {'listo' if red in p['ids'] else 'falló'}")
    if _publicada(p):
        e["estado"] = "parte_1_publicada" if p["parte"] == "parte_1" else "terminado"
        if not p["telegram"]:
            c = copia(ep, ficha, p, "tiktok", fotos, None)
            try:
                s.bot.enviar_video(video, "Video para TikTok. Activa la etiqueta de contenido generado por IA.")
                s.bot.enviar(f"{c['titulo']}\n\n{c['descripcion']}")
                p["telegram"] = True
            except ErrorRed as err:
                resultado.append(f"No pude enviarte el archivo para TikTok: {limpiar(str(err))[:200]}")
    _guardar(s, estado, f"{id_} {p['parte']}: resultado")
    extra = f"\nVotos: A {p['votos']['A']}, B {p['votos']['B']}." if "votos" in p else ""
    s.bot.enviar(f"{ficha['titulo']}, {p['parte'].replace('_', ' ')}{extra}\n" + "\n".join(resultado))


# ---------- Semanal ----------

def semanal(s):
    """Tres indicadores por video: tiempo medio visto, porcentaje visto y seguidores ganados."""
    estado = datos.leer_estado()
    hoy, lineas, registro = date.today(), ["Resumen semanal, videos de los últimos 28 días"], {}
    piezas = [(id_, p) for id_, e in estado["episodios"].items() for p in e["piezas"] if horas_desde(p["fecha"]) < 28 * 24]
    for red, modulo in s.redes.items():
        ids = {p["ids"][red]: (id_, p) for id_, p in piezas if p["ids"].get(red, "dudoso") not in SIN_ID}
        if not ids:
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
    videos, sagas, todas = [], [], []
    for n, id_ in enumerate(ids, 1):
        fotos = datos.leer(f"datos/imagenes/{id_}.json", {})
        videos.append(datos.RAIZ / "salida" / f"largo-{id_}.mp4")
        dur = s.renderizar_largo(datos.episodio(id_), fichas[id_], estado["episodios"][id_]["piezas"][1], fotos, videos[-1], n)
        sagas.append((fichas[id_]["titulo"], dur))
        todas += fotos.values()
    final = datos.RAIZ / "salida" / "largo.mp4"
    total = s.unir(videos, final)
    fuentes = dict.fromkeys(f"{f['nombre']}: {f['url']}" for id_ in ids for f in fichas[id_]["fuentes"])
    descripcion = "\n\n".join([
        f"{len(ids)} decisiones contrarreloj, contadas con lo que sabían a esa hora. Incluye lo que pasó y la opción que no ocurrió, "
        "señalada en pantalla como escenario hipotético.", capitulos(sagas), "Fuentes:\n" + "\n".join(fuentes),
        "Narración generada con IA. " + imagenes.creditos(todas)])
    video_id = s.redes["youtube"].subir(final, f"{len(ids)} decisiones contrarreloj que cambiaron la historia", descripcion,
                                        ["historia", "decisiones", "historia real"], privacidad="private")
    for id_ in ids:
        estado["episodios"][id_]["compilado"] = video_id
    _guardar(s, estado, f"Video largo con {len(ids)} sagas")
    s.bot.enviar(f"Video largo listo, {total / 60:.0f} minutos, subido en privado. Ponle título propio y miniatura, y publícalo cuando quieras: "
                 f"https://studio.youtube.com/video/{video_id}/edit")
