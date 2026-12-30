"""Lo que un guion puede mostrar. Los guiones los escribe Claude con prompts/prompt_maestro.md y se guardan en datos/episodios/."""
from .escenarios import CLIMAS, LUGARES, TONOS, admite
from .objetos import OBJETOS
from .personajes import CARAS, GESTOS
from .validar import CAMARAS


def catalogo(ficha):
    """Qué se puede dibujar en esta historia y dónde."""
    d = ficha["dibujo"]
    capas = {n: OBJETOS[n].capa for n in d["objetos"]}
    r = ["Lugares, con lo que admite cada uno:"]
    for n in d["lugares"]:
        cabe = (["personajes"] if LUGARES[n].suelo is not None else []) + [o for o in capas if admite(n, o)]
        r.append(f"- {n}: {', '.join(cabe) or 'solo iconos o cartel'}")
    if d.get("puntos"):
        r.append(f"- mapa: sin personajes ni objetos, con `ruta` entre {', '.join(d['puntos'])}")
    r.append("Personajes: " + ", ".join(f"{k} ({'grupo de ' + str(p['grupo']) if 'grupo' in p else p.get('nombre', 'una persona')})" for k, p in d["elenco"].items()))
    for titulo, lista in (("Para llevar en la mano (`lleva`)", [o for o, c in capas.items() if c == "mano"]), ("Para `iconos`", list(capas)),
                          ("gesto", GESTOS), ("cara", CARAS), ("clima", CLIMAS), ("tono", TONOS), ("camara", CAMARAS)):
        r.append(f"{titulo}: {', '.join(lista) or 'ninguno'}")
    return "\n".join(r)


if __name__ == "__main__":  # python -m clqs.guion ID
    import sys

    from .datos import fichas
    print(catalogo(fichas()[sys.argv[1]]))
