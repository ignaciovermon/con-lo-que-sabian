"""Convierte una parte del episodio en un MP4 vertical con voz, subtítulos, tarjetas y música."""
import json
import logging
import random
import re
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf
from num2words import num2words
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from . import datos, imagenes, subtitulos, voz
from .subtitulos import AMBAR, H, HIELO, HUESO, TINTA, W

log = logging.getLogger("clqs")
FPS = 30
AW, AH = W * 3 // 2, H * 3 // 2  # los planos se arman a 1,5x para que el zoom no tiemble
CAMA = ("aevalsrc='0.20*sin(2*PI*55*t)+0.12*sin(2*PI*82.4*t)*(0.6+0.4*sin(2*PI*0.13*t))"
        "+0.07*sin(2*PI*110.4*t)':s=48000")


class VideoDefectuoso(RuntimeError):
    pass


def ff(*a):
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", *map(str, a)], capture_output=True, text=True)
    if r.returncode:
        raise VideoDefectuoso("FFmpeg: " + r.stderr[-600:])


# ---------- Contenido ----------

def tramos(ep, ficha, pieza):
    """Lista ordenada de frases con su imagen. `pieza` dice qué parte es y, en la parte 2, cómo quedó el voto."""
    parte, sello, r = pieza["parte"], ficha["sello"], []

    def agregar(voz_, pantalla, visual, clave=None, hipotetica=False, con_sello=True):
        r.append({"voz": voz_, "pantalla": pantalla, "visual": visual, "clave": clave,
                  "hipotetica": hipotetica, "sello": sello if con_sello else ""})

    if parte != "parte_1":
        sello = re.sub(r"^\d{1,2}:\d\d · ", "", sello)
        frase, pct, votos = ep[parte]["aperturas"][pieza["apertura"]], pieza.get("pct"), pieza["votos"]
        total, pcts = votos["A"] + votos["B"], None
        hablada = escrita = frase
        if pct is not None:
            gana = max(votos, key=votos.get)
            pcts = {gana: pct, "AB".replace(gana, ""): 100 - pct}
            hablada = frase.replace("{{pct}}", num2words(pct, lang="es") + " por ciento")
            escrita = frase.replace("{{pct}}", f"{pct}\u00a0%")
        if total < 2:
            hablada = escrita = frase.replace("{{votos_total}}", "pocos")
        else:
            hablada = hablada.replace("{{votos_total}}", num2words(total, lang="es"))
            escrita = escrita.replace("{{votos_total}}", str(total))
        real = ficha["opcion_real"]
        activa = "AB" if pieza["apertura"] == "empate" else (max(pcts, key=pcts.get) if pcts else real)
        titulo = "ASÍ VOTARON" if pcts else "LO QUE PASÓ DE VERDAD"
        agregar(hablada, None, {"tipo": "tarjeta", "titulo": titulo, "activa": activa, "pcts": pcts, "pie": ficha["titulo"]}, con_sello=False)

    for i, e in enumerate(ep[parte]["escenas"], 1):
        hip = e["hipotetica"] or (parte == "parte_2_alternativa" and i == 1)
        agregar(e["texto_voz"], e["texto_subtitulo"], {"tipo": "foto"}, f"{parte}:{i}", hip)

    if parte == "parte_1":
        for frase, activa in zip(ep[parte]["cierre_votacion"], ("AB", "A", "B", "AB")):
            agregar(frase, None, {"tipo": "tarjeta", "titulo": "¿QUÉ HABRÍAS HECHO TÚ?", "activa": activa, "pcts": None,
                                  "pie": "Tu letra y por qué"}, con_sello=False)
    return r


def fotogramas(tiempos):
    """Cuadros de cada plano. Redondea sobre el total para que la imagen no se separe del audio."""
    return [round((t + d) * FPS) - round(t * FPS) for t, _, d in tiempos]


# ---------- Cuadros ----------

def _fuente(tam, peso=700):
    return ImageFont.truetype(str(datos.RAIZ / "fuentes" / f"BarlowCondensed-{peso}.ttf"), tam)


def _virar(img):
    """Lleva cualquier foto a la paleta: duotono tinta-hueso con un resto del color original."""
    duo = ImageOps.colorize(ImageOps.autocontrast(img.convert("L"), cutoff=1), TINTA, HUESO, mid=(104, 102, 98))
    return Image.blend(duo, img, 0.28)


def _neutro():
    franja = Image.new("RGB", (1, 2))
    franja.putpixel((0, 0), (36, 50, 64))
    franja.putpixel((0, 1), TINTA)
    return franja.resize((AW, AH), Image.BICUBIC)


def cuadro_foto(ruta):
    try:
        with Image.open(ruta) as abierta:
            img = ImageOps.exif_transpose(abierta).convert("RGB")
    except (OSError, ValueError, TypeError, Image.DecompressionBombError) as e:
        log.warning("Foto ilegible, uso fondo neutro: %s", e)
        return _neutro()
    if img.width / img.height <= 0.8:
        return _virar(ImageOps.fit(img, (AW, AH), Image.LANCZOS, centering=(.5, .35)))
    # Foto apaisada: ocupa el ancho sobre su propio fondo desenfocado y deja libre la zona del subtítulo
    fondo = ImageOps.fit(img, (AW // 8, AH // 8)).filter(ImageFilter.GaussianBlur(9)).resize((AW, AH), Image.BICUBIC)
    lienzo = Image.blend(_virar(fondo), Image.new("RGB", (AW, AH), TINTA), .55)
    alto = min(round(AW * img.height / img.width), 1600)
    alto = max(alto, 1150)
    frente = _virar(ImageOps.fit(img, (AW, alto), Image.LANCZOS, centering=(.5, .4)))
    lienzo.paste(frente, (0, 1130 - alto // 2 + 40))
    return lienzo


def _partir(texto, fuente, ancho):
    lineas, actual = [], ""
    for p in texto.split():
        prueba = f"{actual} {p}".strip()
        if actual and fuente.getlength(prueba) > ancho:
            lineas.append(actual)
            actual = p
        else:
            actual = prueba
    return lineas + [actual]


def _ajustar(texto, tam, ancho, alto):
    while True:
        f = _fuente(tam)
        lineas = _partir(texto, f, ancho)
        if tam <= 40 or (len(lineas) * tam * 1.12 <= alto and max(map(f.getlength, lineas)) <= ancho):
            return f, "\n".join(lineas)
        tam -= 4


def tarjeta(ficha, titulo, activa, pcts, pie):
    img = Image.new("RGB", (W, H), TINTA)
    d = ImageDraw.Draw(img)
    f, t = _ajustar(titulo, 92, 850, 110)
    d.text((525, 420), t, font=f, fill=HUESO, anchor="mm")
    for y, letra, texto, color in ((560, "A", ficha["opcion_a"], AMBAR), (1010, "B", ficha["opcion_b"], HIELO)):
        apagado = tuple(int(c * .28 + t * .72) for c, t in zip(color, TINTA))
        tinta = TINTA if letra in activa else HUESO
        d.rounded_rectangle((90, y, 960, y + 390), 28, fill=color if letra in activa else apagado)
        alto = 300
        if pcts:
            alto = 180
            d.rounded_rectangle((400, y + 318, 920, y + 346), 14, fill=tuple((c + t) // 2 for c, t in zip(apagado, TINTA)))
            d.rounded_rectangle((400, y + 318, 400 + max(28, 520 * pcts[letra] // 100), y + 346), 14, fill=tinta)
            d.text((920, y + 262), f"{pcts[letra]} %", font=_fuente(96), fill=tinta, anchor="rm")
        d.text((235, y + 195), letra, font=_fuente(300), fill=tinta, anchor="mm")
        f, t = _ajustar(texto, 92, 520, alto)
        d.multiline_text((400, y + (120 if pcts else 195)), t, font=f, fill=tinta, anchor="lm", spacing=4)
    f, t = _ajustar(pie, 64, 850, 150)
    d.multiline_text((525, 1500), t, font=f, fill=HUESO, anchor="mm", align="center")
    return img


# ---------- Montaje ----------

def _musica():
    pistas = sorted(p for p in (datos.RAIZ / "musica").glob("*") if p.suffix.lower() in (".mp3", ".ogg", ".wav", ".m4a", ".flac"))
    return pistas


def _cuadros(partes, fotos, ficha, tmp):
    """Un archivo de imagen por plano. Si falta una foto, repite otra del mismo episodio."""
    reserva, vacias = [f for f in fotos.values() if f], 0
    for i, x in enumerate(partes):
        v = x["visual"]
        if v["tipo"] == "tarjeta":
            img = tarjeta(ficha, v["titulo"], v["activa"], v["pcts"], v["pie"]).resize((AW, AH), Image.BICUBIC)
        else:
            img = None
            for foto in filter(None, [fotos.get(x["clave"]), *(reserva[(i + k) % len(reserva)] for k in range(min(3, len(reserva))))]):
                try:
                    img = cuadro_foto(imagenes.descargar(foto))
                    break
                except Exception as e:
                    log.warning("No se pudo bajar una foto (%s): %s", x["clave"], str(e)[:200])
            if not img:
                vacias += 1
                if vacias > len(partes) / 4:
                    raise VideoDefectuoso("Demasiadas escenas sin fotos: no se pudieron bajar de Wikimedia")
                img = _neutro()
        img.save(tmp / f"{i}.png", compress_level=1)


def renderizar(ep, ficha, pieza, fotos, salida):
    """Genera el video y devuelve su duración en segundos."""
    partes = tramos(ep, ficha, pieza)
    salida = Path(salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as carpeta:
        tmp = Path(carpeta)
        audio, hz, tiempos = voz.narrar([x["voz"] for x in partes])
        sf.write(tmp / "voz.wav", audio, hz)
        cuadros = fotogramas(tiempos)
        total = sum(cuadros) / FPS

        oidas, lineas, sellos = subtitulos.escuchar(tmp / "voz.wav"), [], []
        for x, (t, dur, plano) in zip(partes, tiempos):
            if x["pantalla"]:
                propias = [o for o in oidas if t - .1 <= (o[1] + o[2]) / 2 < t + plano]
                lineas.append((x["pantalla"], subtitulos.tiempos(propias, x["voz"], x["pantalla"], t, t + dur)))
            if x["sello"]:
                nuevo = ("ESCENARIO HIPOTÉTICO" if x["hipotetica"] else x["sello"], t, t + plano, x["hipotetica"])
                if sellos and sellos[-1][0] == nuevo[0]:
                    nuevo = (nuevo[0], sellos.pop()[1], *nuevo[2:])
                sellos.append(nuevo)
        (tmp / "sub.ass").write_text(subtitulos.ass(lineas, sellos), encoding="utf-8")
        _cuadros(partes, fotos, ficha, tmp)

        def clip(i):
            n, quieto = cuadros[i], partes[i]["visual"]["tipo"] == "tarjeta"
            z = "1" if quieto else (f"1+0.10*on/{n}" if i % 2 == 0 else f"1.10-0.10*on/{n}")
            acabado = "" if quieto else ",vignette=PI/5,noise=alls=5:allf=t"
            ff("-i", tmp / f"{i}.png", "-vf",
               f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={FPS}{acabado},format=yuv420p",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", 16, tmp / f"{i}.mp4")

        with ThreadPoolExecutor(3) as ex:
            list(ex.map(clip, range(len(partes))))
        (tmp / "lista.txt").write_text("".join(f"file '{i}.mp4'\n" for i in range(len(partes))))
        pistas = _musica()
        if pistas:
            pista = random.Random(ep["id"] + pieza["parte"]).choice(pistas)
            musica, tono = ["-stream_loop", -1, "-t", total, "-i", pista], "loudnorm=I=-24:TP=-3,aresample=48000"
        else:
            musica, tono = ["-f", "lavfi", "-t", total, "-i", CAMA], "lowpass=f=400,volume=0.5"
        ff("-f", "concat", "-safe", 0, "-i", tmp / "lista.txt", "-i", tmp / "voz.wav", *musica, "-filter_complex",
           f"[0:v]ass={tmp}/sub.ass:fontsdir={datos.RAIZ / 'fuentes'}[v];"
           f"[1:a]aresample=48000,asplit[voz][llave];[2:a]{tono},aformat=channel_layouts=mono[m];"
           "[m][llave]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=350[duck];"
           "[voz][duck]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]",
           "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "fast", "-crf", 21, "-maxrate", "8M", "-bufsize", "16M",
           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-t", total, salida)
    return comprobar(salida, total)


def comprobar(video, esperado):
    """Último control antes de publicar: pistas, tamaño y que imagen y audio duren lo mismo."""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,duration", "-of", "json", str(video)],
                       capture_output=True, text=True, check=True)
    pistas = {s["codec_type"]: s for s in json.loads(r.stdout)["streams"]}
    if set(pistas) != {"video", "audio"} or (pistas["video"]["width"], pistas["video"]["height"]) != (W, H):
        raise VideoDefectuoso(f"Pistas o tamaño incorrectos en {video}")
    v, a = (float(pistas[k]["duration"]) for k in ("video", "audio"))
    if abs(v - esperado) > .15 or abs(a - esperado) > .15:
        raise VideoDefectuoso(f"Desincronizado: video {v:.2f} s, audio {a:.2f} s, esperado {esperado:.2f} s")
    return v


def hoja_contacto(claves, fotos, salida):
    """Miniaturas numeradas de todas las fotos del episodio, para revisarlas de un vistazo."""
    col, w, h = 5, 260, 340
    img = Image.new("RGB", (col * w, (len(claves) + col - 1) // col * h), TINTA)
    d = ImageDraw.Draw(img)
    for i, clave in enumerate(claves):
        x, y = i % col * w, i // col * h
        try:
            mini = cuadro_foto(imagenes.descargar(fotos[clave])).crop((0, 300, AW, 2060)).resize((w - 8, h - 50))
            img.paste(mini, (x + 4, y + 46))
        except Exception as e:
            log.warning("Sin miniatura para %s: %s", clave, str(e)[:150])
            d.text((x + 20, y + 170), "SIN FOTO", font=_fuente(40), fill=AMBAR)
        d.text((x + 10, y + 2), f"{i + 1}", font=_fuente(40), fill=AMBAR)
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    img.save(salida, quality=88)
    return salida
