"""Convierte una parte del episodio en un video con voz, dibujos animados, subtítulos y sonido."""
import json
import re
import subprocess
import tempfile
from pathlib import Path

import soundfile as sf
from num2words import num2words

from . import animacion, sonido, subtitulos, voz
from .animacion import FPS, HORIZONTAL, VERTICAL


class VideoDefectuoso(RuntimeError):
    pass


def ff(*a):
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", *map(str, a)], capture_output=True, text=True)
    if r.returncode:
        raise VideoDefectuoso("FFmpeg: " + r.stderr[-600:])


# ---------- Contenido ----------

def tramos(ep, ficha, pieza):
    """Lista ordenada de frases con lo que se ve. `pieza` dice qué parte es y, en la parte 2, cómo quedó el voto."""
    parte, sello, r, futuro = pieza["parte"], ficha["sello"], [], ficha.get("tipo") == "futuro"
    real = ficha["opcion_real"]

    def agregar(voz_, pantalla, visual, clave=None, hipotetica=False, sello_=""):
        r.append({"voz": voz_, "pantalla": pantalla, "visual": visual, "clave": clave, "hipotetica": hipotetica, "sello": sello_})

    def rotulo(i, hip):
        if hip:
            return "ESCENARIO FUTURO" if futuro else "ESCENARIO HIPOTÉTICO"
        if parte == "parte_2_alternativa":
            return "LO QUE PASÓ DE VERDAD"
        return sello if i in ((2, 3) if parte == "parte_1" else (1, 2)) else ""

    if parte != "parte_1":
        sello = re.sub(r"^\d{1,2}:\d\d · ", "", sello)
        pocos = pieza["apertura"] == "mayoria"  # misma frase que con porcentaje, sin la cifra
        frase, pct, votos = ep[parte]["aperturas"]["porcentaje" if pocos else pieza["apertura"]], pieza.get("pct"), pieza["votos"]
        if pocos:
            frase = frase.replace("El {{pct}}", "La votación")
        total, pcts = votos["A"] + votos["B"], None
        hablada = frase
        if pct is not None:
            gana = max(votos, key=votos.get)
            pcts = {gana: pct, "AB".replace(gana, ""): 100 - pct}
            hablada = frase.replace("{{pct}}", num2words(pct, lang="es") + " por ciento")
        hablada = hablada.replace("Con {{votos_total}} votos", "Sin votos" if not total else f"Con {num2words(total, lang='es')} votos")
        empate = pieza["apertura"] == "empate"
        activa = "AB" if empate else (max(votos, key=votos.get) if pcts or pocos else real)
        titulo = "ASÍ VOTARON" if pcts or pocos else "EMPATE" if empate and futuro else f"PRIMERO, LA OPCIÓN {real}" if futuro else "LO QUE PASÓ DE VERDAD"
        agregar(hablada, None, {"tipo": "tarjeta", "pregunta": False, "titulo": titulo, "activa": activa, "pcts": pcts,
                                "pie": ficha["dibujo"]["titulo"] + " · PARTE 2"})

    for i, e in enumerate(ep[parte]["escenas"], 1):
        hip = e["hipotetica"] or (parte == "parte_2_alternativa" and i == 1) or (futuro and parte != "parte_1")
        agregar(e["texto_voz"], e["texto_subtitulo"], {"tipo": "escena", "dibujo": e["dibujo"]}, f"{parte}:{i}", hip,
                rotulo(i, hip))

    if parte == "parte_1":
        for frase, activa in zip(ep[parte]["cierre_votacion"], ("AB", "A", "B", "AB")):
            agregar(frase, None, {"tipo": "tarjeta", "pregunta": True, "titulo": "¿QUÉ ELEGIRÍAS TÚ?" if futuro else "¿QUÉ HABRÍAS HECHO TÚ?",
                                  "activa": activa, "pcts": None, "pie": "PARTE 2: LO DECIDE EL VOTO"})
    return r


def tramos_largos(ep, ficha, votada, numero):
    """Saga completa para YouTube largo: parte 1, resultado del voto, lo real y la rama imaginada, que solo se ve entera aquí."""
    r = [{"voz": ficha["titulo"] + ".", "pantalla": None, "visual": {"tipo": "portada", "numero": numero}, "clave": None,
          "hipotetica": False, "sello": ""}]
    r += tramos(ep, ficha, {"parte": "parte_1"})[:-1]
    resultado, *votadas = tramos(ep, ficha, votada)
    if votada["parte"] == "parte_2_real":
        real, puente = votadas, []
        otra = tramos(ep, ficha, {**votada, "parte": "parte_2_alternativa", "apertura": "porcentaje", "pct": None})[1:]
    else:
        otra = votadas
        aviso, *real = tramos(ep, ficha, {**votada, "parte": "parte_2_real", "apertura": "pocos_votos", "pct": None})
        frase = f"Primero, la opción {ficha['opcion_real']}." if ficha.get("tipo") == "futuro" else "Primero, lo que pasó de verdad."
        puente = [{**aviso, "voz": frase}]
    return r + [resultado] + puente + real + otra


def fotogramas(tiempos):
    """Cuadros de cada plano. Redondea sobre el total para que la imagen no se separe del audio."""
    return [round((t + d) * FPS) - round(t * FPS) for t, _, d in tiempos]


# ---------- Montaje ----------

def _nombres(ficha):
    """Palabras que se pintan de otro color en el subtítulo: los nombres propios del elenco y del barco."""
    propios = [p.get("nombre", "") for p in ficha["dibujo"]["elenco"].values()] + [ficha["dibujo"].get("barco", "")]
    return frozenset(p.upper() for n in propios for p in n.split() if len(p) > 2)


def armar(partes, tiempos, oidas, ficha, fmt):
    """Del guion medido a los planos que se dibujan. `oidas` son las palabras reconocidas en la voz."""
    cuadros = fotogramas(tiempos)
    inicios = [sum(cuadros[:i]) / FPS for i in range(len(cuadros) + 1)]
    planos, frases, tituladas = [], [], set()
    for i, (x, (t, dur, plano)) in enumerate(zip(partes, tiempos)):
        v, comun = x["visual"], {"ini": inicios[i], "fin": inicios[i + 1], "sello": x["sello"], "hipotetica": x["hipotetica"]}
        if x["pantalla"]:
            propias = [o for o in oidas if t - .1 <= (o[1] + o[2]) / 2 < t + plano]
            marcas = subtitulos.tiempos(propias, x["voz"], x["pantalla"], t, t + dur)
            frases.append([(p, *m) for p, m in zip(x["pantalla"].split(), marcas)])
        if v["tipo"] == "tarjeta" and v["pregunta"] and planos and planos[-1].get("pregunta"):
            planos[-1]["fin"] = comun["fin"]
            planos[-1]["marcas"].append(comun["ini"])
        elif v["tipo"] == "tarjeta":
            planos.append({**comun, "tipo": "tarjeta", "pregunta": v["pregunta"], "titulo_tarjeta": v["titulo"], "activa": v["activa"],
                           "pcts": v["pcts"], "pie": v["pie"], "marcas": [comun["ini"]]})
        elif v["tipo"] == "portada":
            planos.append({**comun, "tipo": "portada", "numero": v["numero"], "nombre": ficha["titulo"], "epoca": ficha["sello"]})
        else:
            parte = x["clave"].split(":")[0]
            titulo = (ficha["dibujo"]["titulo"], "PARTE 1") if parte == "parte_1" and parte not in tituladas and fmt is VERTICAL else None
            tituladas.add(parte)
            planos.append({**comun, "tipo": "escena", "dibujo": v["dibujo"], "titulo": titulo})
    return animacion.Video(fmt.w, fmt.h, ficha["dibujo"], (ficha["opcion_a"], ficha["opcion_b"]), planos, animacion.grupos(frases), _nombres(ficha))


VIENTO = {"ventisca": 1, "nieve": .7, "lluvia": .8, "polvo": .7}
AL_AIRE = {"mar": .5, "mar_hielo": .6, "estrecho": .6, "costa_rocosa": .5, "cordillera": .6, "isla_helada": .7, "desierto": .4}


def _banda_sonora(voz_, hz, v, total, semilla):
    golpes, viento = [], []
    for p in v.planos:
        d = p.get("dibujo") or v.ficha["portada"]
        viento.append((p["ini"], p["fin"], max(VIENTO.get(d["clima"], 0), AL_AIRE.get(d["lugar"], 0))))
        golpes += [p["ini"] + .15 + .45 * i for i in range(len(d.get("iconos") or []))] + ([p["ini"] + .2] if d.get("cartel") else [])
        golpes += p.get("marcas", [])[1:]
    return sonido.mezclar(voz_, hz, total, [p["ini"] for p in v.planos[1:]], golpes, viento, semilla)


def renderizar(ep, ficha, pieza, salida):
    """Video vertical de una parte. Devuelve su duración en segundos."""
    return _montar(tramos(ep, ficha, pieza), ficha, salida, VERTICAL, ep["id"] + pieza["parte"])


def renderizar_largo(ep, ficha, votada, salida, numero):
    """Saga completa en horizontal."""
    return _montar(tramos_largos(ep, ficha, votada, numero), ficha, salida, HORIZONTAL, ep["id"])


def unir(videos, salida):
    """Une las sagas sin volver a comprimir la imagen: todas salen con los mismos ajustes."""
    _concatenar(videos, ["-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", salida])
    return comprobar(salida, sum(map(duracion, videos)), HORIZONTAL, .1 * len(videos) + .1)


def _concatenar(videos, resto):
    with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8") as lista:
        lista.write("".join(f"file '{Path(v).resolve()}'\n" for v in videos))
        lista.flush()
        ff("-f", "concat", "-safe", 0, "-i", lista.name, *resto)


def _montar(partes, ficha, salida, fmt, semilla):
    salida = Path(salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as carpeta:
        tmp = Path(carpeta)
        audio, hz, tiempos = voz.narrar([x["voz"] for x in partes])
        sf.write(tmp / "voz.wav", audio, hz)
        cuadros = sum(fotogramas(tiempos))
        total = cuadros / FPS
        v = armar(partes, tiempos, subtitulos.escuchar(tmp / "voz.wav"), ficha, fmt)
        sf.write(tmp / "mezcla.wav", _banda_sonora(audio, hz, v, total, semilla), sonido.HZ)
        _concatenar(animacion.dibujar(v, cuadros, tmp), [
            "-i", tmp / "mezcla.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000",
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-t", total, salida])
    return comprobar(salida, total, fmt)


def duracion(video):
    return float(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=duration", "-of", "csv=p=0",
                                 str(video)], capture_output=True, text=True, check=True).stdout)


def comprobar(video, esperado, fmt=VERTICAL, margen=.15):
    """Último control antes de publicar: pistas, tamaño y que imagen y audio duren lo mismo."""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,duration", "-of", "json", str(video)],
                       capture_output=True, text=True, check=True)
    pistas = {s["codec_type"]: s for s in json.loads(r.stdout)["streams"]}
    if set(pistas) != {"video", "audio"} or (pistas["video"]["width"], pistas["video"]["height"]) != (fmt.w, fmt.h):
        raise VideoDefectuoso(f"Pistas o tamaño incorrectos en {video}")
    v, a = (float(pistas[k]["duration"]) for k in ("video", "audio"))
    if abs(v - esperado) > margen or abs(a - esperado) > margen:
        raise VideoDefectuoso(f"Desincronizado: video {v:.2f} s, audio {a:.2f} s, esperado {esperado:.2f} s")
    return v
