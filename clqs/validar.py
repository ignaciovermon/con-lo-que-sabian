"""Valida un episodio contra su ficha. Uso: python validar.py episodio.json sucesos.json

Solo usa la biblioteca estándar. Sale con código 1 si hay errores, para frenar el flujo automático.
"""
import json
import re
import sys

CPS, PAUSA = 17.0, 0.28  # ritmo medido de la voz em_alex a velocidad 0,98
PEDIR = r"s[ií]gue(me|nos)|dale (like|me gusta)|\blike\b|suscr[ií]b|compart[ea]|etiqueta a|comenta s[ií]\b|(para|espera|ver) la parte (2|dos)|link en|enlace en la bio"
RELLENO = r"en este video|hoy te (cuento|traigo)|b[aá]sicamente|es importante|incre[ií]ble|impactante|no vas a creer|\bhola\b|bienvenid"
CLAVES_ESCENA = {"texto_voz", "texto_subtitulo", "hechos", "hipotetica", "tipo_plano", "consulta_imagen_dominio_publico", "prompt_visual"}
PLANOS = {"rostro", "objeto", "mapa", "documento", "lugar"}


def segundos(texto):
    return len(texto) / CPS + PAUSA


def numeros(texto):
    return set(re.findall(r"\d+(?:[.:,]\d+)*", texto))


def validar(ep, ficha):
    errores, duraciones = [], {}
    hechos = {h["id"]: h["texto"] for h in ficha["hechos"]}
    real = ficha["opcion_real"]
    otra = "A" if real == "B" else "B"

    def mal(donde, que):
        errores.append(f"{donde}: {que}")

    def revisar_texto(donde, texto):
        for patron, motivo in ((PEDIR, "pide interacción"), (RELLENO, "relleno")):
            if m := re.search(patron, texto, re.I):
                mal(donde, f"{motivo}: «{m.group()}»")

    for parte in ("parte_1", "parte_2_real", "parte_2_alternativa"):
        bloque = ep[parte]
        escenas = bloque["escenas"]
        total = 0.0
        for i, x in enumerate(escenas, 1):
            donde = f"{parte}, escena {i}"
            if set(x) != CLAVES_ESCENA:
                mal(donde, f"claves incorrectas {sorted(set(x) ^ CLAVES_ESCENA)}")
                continue
            revisar_texto(donde, x["texto_voz"] + " " + x["texto_subtitulo"])
            dur = segundos(x["texto_voz"])
            total += dur
            if dur > 4.3:
                mal(donde, f"dura {dur:.1f} s, más de 4")
            if re.search(r"\d", x["texto_voz"]):
                mal(donde, "cifras en texto_voz: van en palabras")
            faltan = [h for h in x["hechos"] if h not in hechos]
            if faltan:
                mal(donde, f"hechos inexistentes {faltan}")
            respaldo = numeros(" ".join(hechos.get(h, "") for h in x["hechos"]))
            if sueltos := numeros(x["texto_subtitulo"]) - respaldo:
                mal(donde, f"cifras sin respaldo {sorted(sueltos)}")
            if x["tipo_plano"] not in PLANOS:
                mal(donde, f"tipo_plano desconocido «{x['tipo_plano']}»")
            if bool(x["consulta_imagen_dominio_publico"]) == bool(x["prompt_visual"]):
                mal(donde, "debe llevar consulta de imagen o prompt visual, uno solo")
            if x["hipotetica"] and parte != "parte_2_alternativa":
                mal(donde, "escena hipotética fuera de la rama alternativa")
            if i > 2 and len({e["tipo_plano"] for e in escenas[i - 3:i]}) == 1:
                mal(donde, "tercer plano seguido del mismo tipo")
        if parte == "parte_1":
            if len(escenas[0]["texto_voz"]) > 55:
                mal(parte, "el gancho supera 55 caracteres")
            cierre = bloque["cierre_votacion"]
            if len(cierre) != 4 or not cierre[1].startswith("A:") or not cierre[2].startswith("B:"):
                mal(parte, "cierre_votacion no tiene pregunta, A, B y despedida")
            total += sum(segundos(t) for t in cierre)
            for t in cierre:
                revisar_texto(parte + ", cierre", t)
        else:
            esperadas = {"porcentaje", "pocos_votos", "empate"} if parte == "parte_2_real" else {"porcentaje"}
            ap = bloque["aperturas"]
            if set(ap) != esperadas:
                mal(parte, f"aperturas debe tener {sorted(esperadas)}")
            if "{{pct}}" not in ap.get("porcentaje", ""):
                mal(parte, "falta {{pct}} en la apertura")
            if parte == "parte_2_real" and "{{votos_total}}" not in ap.get("pocos_votos", ""):
                mal(parte, "falta {{votos_total}} en la apertura con pocos votos")
            total += segundos(ap.get("porcentaje", ""))
        if not 30 <= total <= 60:
            mal(parte, f"dura {total:.0f} s, fuera de 30 a 60")
        duraciones[parte] = round(total, 1)

    alt = ep["parte_2_alternativa"]["escenas"]
    if not alt[0]["texto_voz"].startswith(f"En la realidad no ocurrió esto, pero si hubieran elegido {otra}"):
        mal("parte_2_alternativa", f"la escena 1 no declara el escenario hipotético con la opción {otra}")
    if not any(x["hipotetica"] for x in alt):
        mal("parte_2_alternativa", "ninguna escena marcada como hipotética")
    if any(x["hipotetica"] for x in alt[-2:]):
        mal("parte_2_alternativa", "las dos últimas escenas deben volver a lo real")

    seo = ep["seo_y_copy"]
    clave = seo["palabra_clave"].lower()
    if clave not in " ".join(x["texto_voz"] for x in ep["parte_1"]["escenas"]).lower():
        mal("seo", "la palabra clave no se oye en la parte 1")
    for t in ("titulo_parte_1", "titulo_parte_2"):
        if len(seo[t]) > 70:
            mal("seo", f"{t} supera 70 caracteres")
        revisar_texto("seo, " + t, seo[t])
    for red in ("tiktok", "reels", "shorts"):
        d = seo[red]["descripcion"]
        revisar_texto("seo, " + red, d)
        if len(d) > 300:
            mal("seo", f"descripción de {red} supera 300 caracteres")
        if clave not in d.lower():
            mal("seo", f"descripción de {red} sin la palabra clave")
        if not 3 <= len(seo[red]["hashtags"]) <= 5:
            mal("seo", f"{red} necesita de 3 a 5 hashtags")
    if len({seo[r]["descripcion"] for r in ("tiktok", "reels", "shorts")}) < 3:
        mal("seo", "descripciones repetidas entre redes")
    return errores, duraciones


if __name__ == "__main__":
    episodio = json.load(open(sys.argv[1], encoding="utf-8"))
    fichas = {f["id"]: f for f in json.load(open(sys.argv[2], encoding="utf-8"))}
    if episodio["id"] not in fichas:
        sys.exit(f"No hay ficha para {episodio['id']}")
    errores, duraciones = validar(episodio, fichas[episodio["id"]])
    print("Duración estimada (s):", duraciones)
    print("\n".join("ERROR  " + e for e in errores) or "Sin errores")
    sys.exit(bool(errores))
