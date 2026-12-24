"""Valida un episodio contra su ficha. Uso: python -m clqs.validar episodio.json sucesos.json

Sale con código 1 si hay errores, para frenar el flujo automático.
"""
import json
import re
import sys

from . import escenarios, objetos, personajes

CPS, PAUSA = 17.0, 0.28  # ritmo medido de la voz em_alex a velocidad 0,98
PEDIR = r"s[ií]gue(me|nos)|dale (like|me gusta)|\blike\b|suscr[ií]b|compart[ea]|etiqueta a|comenta s[ií]\b|(para|espera|ver) la parte (2|dos)|link en|enlace en la bio"
RELLENO = r"en este video|hoy te (cuento|traigo)|b[aá]sicamente|es importante|incre[ií]ble|impactante|no vas a creer|\bhola\b|bienvenid"
CLAVES_ESCENA = {"texto_voz", "texto_subtitulo", "hechos", "hipotetica", "dibujo"}
CLAVES_DIBUJO = {"lugar", "personajes", "objetos", "clima", "tono", "camara"}
OPCIONALES = {"ruta", "iconos", "cartel", "sin_nombre"}
CAMARAS = ("acercar", "alejar", "izquierda", "derecha", "quieta")


def segundos(texto):
    return len(texto) / CPS + PAUSA


def _dibujo(escena):
    return escena["dibujo"] if isinstance(escena.get("dibujo"), dict) else {}


def _lugar(escena):
    return _dibujo(escena).get("lugar")


def _cuadro(escena):
    return json.dumps({k: v for k, v in _dibujo(escena).items() if k not in ("camara", "tono")}, sort_keys=True)


def numeros(texto):
    return set(re.findall(r"\d+(?:[.:,]\d+)*", texto))


def validar_dibujo(d, ficha):
    """Errores de una puesta en escena. Solo se puede usar lo que la ficha permite: así no aparece un teléfono en 1553."""
    if not isinstance(d, dict) or not CLAVES_DIBUJO <= set(d) <= CLAVES_DIBUJO | OPCIONALES:
        return [f"dibujo debe llevar {sorted(CLAVES_DIBUJO)} y, si hace falta, {sorted(OPCIONALES)}"]
    r, f = [], ficha["dibujo"]
    for campo, validos in (("clima", escenarios.CLIMAS), ("tono", escenarios.TONOS), ("camara", CAMARAS)):
        if d[campo] not in validos:
            r.append(f"{campo} desconocido «{d[campo]}», usa {list(validos)}")
    es_mapa, sitio = d["lugar"] == "mapa", escenarios.LUGARES.get(d["lugar"])
    if es_mapa:
        ruta = d.get("ruta") or []
        if not 1 <= len(ruta) <= 5 or not set(ruta) <= set(f.get("puntos", {})):
            r.append(f"el mapa necesita una ruta de 1 a 5 puntos entre {list(f.get('puntos', {}))}")
        if d["personajes"] or d["objetos"]:
            r.append("el mapa va sin personajes ni objetos")
    elif d["lugar"] not in f["lugares"]:
        return r + [f"lugar «{d['lugar']}» no permitido, usa {f['lugares']}"]
    elif d.get("ruta"):
        r.append("ruta solo va con lugar mapa")
    if d["personajes"] and not es_mapa and sitio.suelo is None:
        r.append(f"en {d['lugar']} no hay dónde pisar: quita los personajes")
    if len(d["personajes"]) > 3 or len({p.get("quien") for p in d["personajes"]}) != len(d["personajes"]):
        r.append("máximo 3 personajes, sin repetir")
    if sum("grupo" in f["elenco"].get(p.get("quien"), {}) for p in d["personajes"]) > 1:
        r.append("máximo un grupo por escena")
    for p in d["personajes"]:
        if not {"quien", "gesto", "cara"} <= set(p) <= {"quien", "gesto", "cara", "lleva"}:
            r.append("cada personaje lleva quien, gesto, cara y, si hace falta, lleva")
            continue
        if p["quien"] not in f["elenco"]:
            r.append(f"personaje «{p['quien']}» fuera del elenco {list(f['elenco'])}")
        if p["gesto"] not in personajes.GESTOS or p["cara"] not in personajes.CARAS:
            r.append(f"gesto o cara desconocidos: {p['gesto']}, {p['cara']}")
        if (x := p.get("lleva")) and (x not in f["objetos"] or objetos.OBJETOS[x].capa != "mano"):
            r.append(f"«{x}» no se puede llevar en la mano en esta ficha")
    if len(d["objetos"]) > 2:
        r.append("máximo 2 objetos")
    for x in d["objetos"]:
        if x not in f["objetos"]:
            r.append(f"objeto «{x}» no permitido, usa {f['objetos']}")
        elif not es_mapa and (objetos.OBJETOS[x].capa not in ("agua", "suelo") or getattr(sitio, objetos.OBJETOS[x].capa) is None):
            r.append(f"«{x}» no puede estar en {d['lugar']}; quizás sirva como icono")
    iconos = d.get("iconos") or []
    if len(iconos) > 3 or any(set(i) != {"objeto", "tachado"} or i["objeto"] not in f["objetos"] for i in iconos):
        r.append("iconos: hasta 3, con objeto de la ficha y tachado")
    if len(d.get("cartel") or "") > 14 or (iconos and d.get("cartel")):
        r.append("cartel de hasta 14 letras y sin iconos")
    if not (es_mapa or d["personajes"] or d["objetos"] or iconos or d.get("cartel")):
        r.append("escena vacía")
    return r


def validar(ep, ficha):
    errores, duraciones = [], {}
    hechos = {h["id"]: h["texto"] for h in ficha["hechos"]}
    real = ficha["opcion_real"]
    otra = "A" if real == "B" else "B"
    futuro = ficha.get("tipo") == "futuro"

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
            for e in validar_dibujo(x["dibujo"], ficha):
                mal(donde, e)
            if isinstance(x["dibujo"], dict) and (sueltos := numeros(x["dibujo"].get("cartel") or "") - respaldo):
                mal(donde, f"cartel con cifras sin respaldo {sorted(sueltos)}")
            if x["hipotetica"] and parte != "parte_2_alternativa" and not futuro:
                mal(donde, "escena hipotética fuera de la rama alternativa")
            if i > 1 and _cuadro(x) == _cuadro(escenas[i - 2]):
                mal(donde, "el dibujo repite el de la escena anterior")
            if i > 2 and len({_lugar(e) for e in escenas[i - 3:i]}) == 1:
                mal(donde, "tercera escena seguida en el mismo lugar")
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
    aviso = f"Esto es un escenario, no una predicción. Si eligiéramos {otra}" if futuro else f"En la realidad no ocurrió esto, pero si hubieran elegido {otra}"
    if not alt[0]["texto_voz"].startswith(aviso):
        mal("parte_2_alternativa", f"la escena 1 debe empezar con «{aviso}…»")
    if futuro:
        if not ep["parte_2_real"]["escenas"][0]["texto_voz"].startswith("Esto es un escenario, no una predicción"):
            mal("parte_2_real", "la escena 1 debe empezar con «Esto es un escenario, no una predicción»")
    elif not any(x["hipotetica"] for x in alt):
        mal("parte_2_alternativa", "ninguna escena marcada como hipotética")
    elif any(x["hipotetica"] for x in alt[-2:]):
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
