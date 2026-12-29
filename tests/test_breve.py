from herramientas import breve

TEXTO = """
id: prueba-1900
titulo: Una prueba
anio: 1900
sello: 1900 · CHILE
protagonista: Alguien
a: Ir
b: Quedarse
real: A
sabia: Uno
f1: Sitio uno | https://uno.cl/x
f2: Sitio dos | https://dos.cl/y
h1: En 1900 pasó algo. | f1 f2
disputa: Una duda
dibujo: PRUEBA
elenco: ana = nina nombre=Ana talla=.8
elenco: gente = pampino grupo=4 abrigo=0xD8C7A0
lugares: costa escuela
objetos: gong farol reloj
punto: Punta Arenas -53.1 -70.9
portada: costa ana.señala.serio +gong %tension

== parte_1
Es el año [mil novecientos=1900]. | h1 @costa ana.señala.asustado.farol gente.quieto.serio +gong ~lluvia %noche !reloj !-reloj
El mapa. | h1 @mapa >Punta_Arenas
== real
% El {{pct}} fue.
0 Con {{votos_total}} votos, esto.
= Empate.
Fue así. | @escuela ana.quieto.serio $1900
== alt
% El {{pct}} se quedó.
aviso | @costa ana.piensa.serio
* Quizás pasaba algo. | @escuela ana.quieto.serio
== seo
clave: prueba
titulo_1: T1
titulo_2: T2
tiktok: Prueba uno | historia chile uno
reels: Prueba dos | historia chile dos
shorts: Prueba tres | Historia Chile Shorts
"""


def test_un_texto_breve_se_convierte_en_ficha_y_guion():
    f, ep = breve.leer(TEXTO)
    assert f["id"] == ep["id"] == "prueba-1900" and f["anio"] == 1900 and f["opcion_real"] == "A"
    assert f["hechos"] == [{"id": "h1", "texto": "En 1900 pasó algo.", "fuentes": ["f1", "f2"]}]
    assert f["dibujo"]["elenco"]["gente"] == {"traje": "pampino", "grupo": 4, "abrigo": "0xD8C7A0"}
    assert f["dibujo"]["elenco"]["ana"]["talla"] == .8 and f["dibujo"]["puntos"] == {"Punta Arenas": [-53.1, -70.9]}
    uno, mapa = ep["parte_1"]["escenas"]
    assert uno["texto_voz"] == "Es el año mil novecientos." and uno["texto_subtitulo"] == "Es el año 1900." and uno["hechos"] == ["h1"]
    d = uno["dibujo"]
    assert d["personajes"][0] == {"quien": "ana", "gesto": "señala", "cara": "asustado", "lleva": "farol"} and d["clima"] == "lluvia"
    assert d["iconos"] == [{"objeto": "reloj", "tachado": False}, {"objeto": "reloj", "tachado": True}] and d["camara"] != mapa["dibujo"]["camara"]
    assert mapa["dibujo"]["ruta"] == ["Punta Arenas"]
    assert ep["parte_1"]["cierre_votacion"] == ["¿Qué habrías hecho tú?", "A: ir.", "B: quedarse.", "Deja tu letra y dime por qué."]
    assert ep["parte_2_real"]["escenas"][0]["dibujo"]["cartel"] == "1900" and set(ep["parte_2_real"]["aperturas"]) == {"porcentaje", "pocos_votos", "empate"}
    alt = ep["parte_2_alternativa"]["escenas"]
    assert alt[0]["texto_voz"] == "En la realidad no ocurrió esto, pero si hubieran elegido B…" and [e["hipotetica"] for e in alt] == [False, True]
    assert ep["seo_y_copy"]["reels"] == {"descripcion": "Prueba dos", "hashtags": ["#historia", "#chile", "#dos"]}
