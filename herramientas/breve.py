"""Escribe una historia nueva a partir de un texto corto. Uso: python -m herramientas.breve historias/ID.txt [...]

Guarda la ficha en datos/sucesos.json y el guion en datos/episodios/ID.json, y muestra lo que no cumple las reglas.
Cada escena va en una línea: lo que se dice, « | » y el dibujo. «[mil novecientos=1900]» se oye en palabras y se lee en cifras.
En el dibujo: h1,h2 hechos · @lugar · quien.gesto.cara.lleva · +objeto · ~clima · %tono · !icono · !-tachado · $cartel · >punto;punto.
Un «*» al comienzo marca una escena hipotética. Hay ejemplos en la carpeta historias/.
"""
import json
import re
import sys
from pathlib import Path

from clqs import datos
from clqs.validar import validar

CAMARAS = ("acercar", "derecha", "alejar", "izquierda")


def _dibujo(partes, camara="acercar"):
    d = {"lugar": "", "personajes": [], "objetos": [], "clima": "despejado", "tono": "neutro", "camara": camara}
    hechos = []
    for p in partes:
        signo, resto = p[0], p[1:].replace("_", " ")
        if signo == "@":
            d["lugar"] = p[1:]
        elif signo == "+":
            d["objetos"].append(p[1:])
        elif signo in "~%":
            d["clima" if signo == "~" else "tono"] = p[1:]
        elif signo == "!":
            d.setdefault("iconos", []).append({"objeto": p[1:].lstrip("-"), "tachado": p[1] == "-"})
        elif signo == "$":
            d["cartel"] = resto
        elif signo == ">":
            d["ruta"] = resto.split(";")
        elif re.fullmatch(r"h\d+(,h\d+)*", p):
            hechos = p.split(",")
        else:
            d["personajes"].append(dict(zip(("quien", "gesto", "cara", "lleva"), p.split("."))))
    return d, hechos


def _persona(texto):
    traje, *resto = texto.split()
    r = {"traje": traje}
    for x in resto:
        k, v = x.split("=")
        r[k] = int(v) if k == "grupo" else float(v) if k == "talla" else v.replace("_", " ")
    return r


def _escenas(lineas, otra):
    r = []
    for i, linea in enumerate(lineas):
        voz, dibujo = linea.rsplit(" | ", 1)
        hipotetica = voz.startswith("* ")
        voz = voz.removeprefix("* ")
        if voz == "aviso":
            voz = f"En la realidad no ocurrió esto, pero si hubieran elegido {otra}…"
        d, hechos = _dibujo(dibujo.split(), CAMARAS[i % 4])
        r.append({"texto_voz": re.sub(r"\[(.+?)=.+?\]", r"\1", voz), "texto_subtitulo": re.sub(r"\[.+?=(.+?)\]", r"\1", voz),
                  "hechos": hechos, "hipotetica": hipotetica, "dibujo": d})
    return r


def _minuscula(s):
    return s[0].lower() + s[1:]


def leer(texto):
    """Devuelve (ficha, guion)."""
    cabeza, *resto = re.split(r"^== (\w+)\n", texto, flags=re.M)
    campos = [linea.split(": ", 1) for linea in cabeza.strip().splitlines() if linea.strip()]
    uno, varios = dict(campos), lambda k: [v for c, v in campos if c == k]
    partes = {k: [x for x in v.strip().splitlines() if x.strip()] for k, v in zip(resto[::2], resto[1::2])}
    fuentes = [(k, *v.split(" | ")) for k, v in campos if re.fullmatch(r"f\d+", k)]
    hechos = [(k, *v.rsplit(" | ", 1)) for k, v in campos if re.fullmatch(r"h\d+", k)]
    puntos = [v.rsplit(" ", 2) for v in varios("punto")]
    dibujo = {"titulo": uno["dibujo"], "elenco": {k: _persona(v) for k, v in (e.split(" = ") for e in varios("elenco"))},
              "lugares": uno["lugares"].split(), "objetos": uno["objetos"].split(),
              "portada": _dibujo(["@" + uno["portada"].split()[0], *uno["portada"].split()[1:]])[0]}
    if puntos:
        dibujo["puntos"] = {n: [float(a), float(b)] for n, a, b in puntos}
    ficha = {"id": uno["id"], "titulo": uno["titulo"], "anio": int(uno["anio"]), "sello": uno["sello"], "protagonista": uno["protagonista"],
             "lo_que_sabia": varios("sabia"), "opcion_a": uno["a"], "opcion_b": uno["b"], "opcion_real": uno["real"],
             "hechos": [{"id": k, "texto": t, "fuentes": f.split()} for k, t, f in hechos], "disputas": varios("disputa"),
             "fuentes": [{"id": k, "nombre": n, "url": u} for k, n, u in fuentes], "dibujo": dibujo, "estado": "pendiente_revision_humana"}

    def parte(nombre):
        nombres = {"%": "porcentaje", "0": "pocos_votos", "=": "empate"}
        return {"aperturas": {nombres[x[0]]: x[2:] for x in partes[nombre] if x[:2] in ("% ", "0 ", "= ")},
                "escenas": _escenas([x for x in partes[nombre] if x[:2] not in ("% ", "0 ", "= ")], otra)}

    otra = "B" if uno["real"] == "A" else "A"
    seo = dict(x.split(": ", 1) for x in partes["seo"])
    copia = {"palabra_clave": seo["clave"], "titulo_parte_1": seo["titulo_1"], "titulo_parte_2": seo["titulo_2"]}
    for red in ("tiktok", "reels", "shorts"):
        texto_red, etiquetas = seo[red].split(" | ")
        copia[red] = {"descripcion": texto_red, "hashtags": ["#" + e for e in etiquetas.split()]}
    return ficha, {
        "id": uno["id"],
        "parte_1": {"escenas": _escenas(partes["parte_1"], otra),
                    "cierre_votacion": ["¿Qué habrías hecho tú?", f"A: {_minuscula(uno['a'])}.", f"B: {_minuscula(uno['b'])}.", "Deja tu letra y dime por qué."]},
        "parte_2_real": parte("real"), "parte_2_alternativa": parte("alt"), "seo_y_copy": copia}


def main(rutas):
    libro, fallas = datos.RAIZ / "datos/sucesos.json", 0
    for ruta in rutas:
        ficha, ep = leer(Path(ruta).read_text(encoding="utf-8"))
        errores, duraciones = validar(ep, ficha)
        print(ficha["id"], duraciones, *("\n  ERROR " + e for e in errores))
        fallas += len(errores)
        todas = json.loads(libro.read_text(encoding="utf-8"))
        sitio = next((i for i, f in enumerate(todas) if f["id"] == ficha["id"]), None)
        if sitio is None:
            sitio = sum(f["estado"] == "pendiente_revision_humana" for f in todas)
            todas.insert(sitio, ficha)
        else:
            todas[sitio] = ficha
        libro.write_text(json.dumps(todas, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        (datos.RAIZ / f"datos/episodios/{ficha['id']}.json").write_text(json.dumps(ep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return fallas


if __name__ == "__main__":
    sys.exit(bool(main(sys.argv[1:])))
