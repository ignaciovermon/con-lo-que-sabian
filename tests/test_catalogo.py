"""Cada pieza 3D del catálogo se prueba de verdad: se arma, se pinta y se mira que haya algo."""
import numpy as np
import pytest

from clqs import escenarios, objetos, personajes
from clqs.formas import Malla, girar, mover, ruido
from clqs.motor import Ambiente, Camara, Motor, Nodo, proyectar

TODOS_LOS_TRAJES = sorted(personajes.TRAJES)
NADA = Ambiente(nubes=0., densidad=0.)


@pytest.fixture(scope="module")
def motor():
    return Motor(180, 320, 1)


def pintar(motor, nodos, amb=NADA, cam=Camara((0, 1, 4.2), (0, .95, 0), 32, 4.2, 0.)):
    motor.olvidar()
    return motor.pintar(nodos, amb, cam, 1.)[..., :3].astype(int)


def vestido(motor, traje="civil_1900", **k):
    return pintar(motor, personajes.persona(personajes.crear({"traje": traje}), np.eye(4), .5, **k))


@pytest.mark.parametrize("nombre", sorted(set(escenarios.LUGARES) - {"mapa"}))
@pytest.mark.parametrize("tono", ["neutro", "tension", "noche"])
def test_cada_lugar_se_ve_con_cualquier_luz(motor, nombre, tono):
    img = pintar(motor, [Nodo(escenarios.LUGARES[nombre].malla(), np.eye(4))], escenarios.ambiente(nombre, tono, 1.), Camara((0, 1.4, 4.5), (0, 1.4, 0), 40, 4.5, .2))
    assert img.std() > 5 and 6 < img.mean() < 215


@pytest.mark.parametrize("nombre", sorted(n for n, x in escenarios.LUGARES.items() if x.suelo is not None))
def test_el_piso_de_cada_lugar_queda_a_la_altura_de_los_pies(nombre):
    """Rayo vertical en los sitios donde se para la gente: el suelo está casi en y = 0 y nada los atraviesa."""
    d = escenarios.LUGARES[nombre].malla().datos[:, :3].reshape(-1, 3, 3).astype(float)
    for x, z in ((0., 0.), (-.8, -.1), (.8, .3)):
        a, b, c = d[:, 0, [0, 2]], d[:, 1, [0, 2]], d[:, 2, [0, 2]]
        cruz = lambda p, q: (q[:, 0] - p[:, 0]) * (z - p[:, 1]) - (q[:, 1] - p[:, 1]) * (x - p[:, 0])
        s = np.stack([cruz(a, b), cruz(b, c), cruz(c, a)], 1)
        dentro = ((s >= 0).all(1) | (s <= 0).all(1)) & (np.abs(s.sum(1)) > 1e-9)
        w = s[dentro][:, [1, 2, 0]] / s[dentro].sum(1, keepdims=True)
        alturas = (w * d[dentro][:, :, 1]).sum(1)
        bajas = alturas[alturas < 1.9]
        assert len(bajas) and -.02 <= bajas.max() < .16, (nombre, x, z, bajas)


@pytest.mark.parametrize("nombre", sorted(objetos.OBJETOS))
def test_cada_objeto_tiene_volumen_y_se_ve(motor, nombre):
    o = objetos.OBJETOS[nombre]
    a, b = o.malla().limites()
    r = float((b - a).max())
    centro = (a + b) / 2
    cam = Camara((centro[0], centro[1], centro[2] + 2.6 * r), tuple(centro), 32, 2.6 * r, 0.)
    dif = np.abs(pintar(motor, [Nodo(o.malla(), np.eye(4))], cam=cam) - pintar(motor, [], cam=cam)).sum(-1) > 20
    assert (b - a).min() > .003 and dif.sum() > 250
    assert {"mano": 3., "icono": .7, "suelo": 7., "agua": 17.}[o.capa] >= r and o.ancho > 0


@pytest.mark.parametrize("nombre", sorted(n for n, o in objetos.OBJETOS.items() if o.capa in ("suelo", "icono")))
def test_los_objetos_se_apoyan_en_el_suelo(nombre):
    assert -.45 < objetos.OBJETOS[nombre].malla().limites()[0][1] < .5


@pytest.mark.parametrize("traje", TODOS_LOS_TRAJES)
def test_cada_traje_mide_lo_que_una_persona(traje):
    p = personajes.crear({"traje": traje})
    pts = np.concatenate([n.malla.datos[:, :3].astype(float) @ n.matriz[:3, :3].T + n.matriz[:3, 3] for n in personajes.persona(p, np.eye(4), .5)])
    assert -.05 < pts[:, 1].min() < .06 and abs(pts[:, 1].max() - personajes.altura(p)) < .13
    assert np.ptp(pts[:, 0]) < 1.


def test_los_trajes_se_distinguen_entre_si(motor):
    vistas = [vestido(motor, t) for t in TODOS_LOS_TRAJES]
    for i, a in enumerate(vistas):
        for b in vistas[:i]:
            assert np.abs(a - b).mean() > .15


@pytest.mark.parametrize("campo,opciones", [("gesto", personajes.GESTOS), ("cara", personajes.CARAS)])
def test_cada_gesto_y_cara_cambia_el_dibujo(motor, campo, opciones):
    base = {"gesto": "quieto", "cara": "serio"}
    vistas = {vestido(motor, **{**base, campo: o}).tobytes() for o in opciones}
    assert len(vistas) == len(opciones)


def test_lo_que_se_lleva_va_en_la_mano():
    malla = objetos.OBJETOS["carta"].malla()
    r = personajes.persona(personajes.crear({"traje": "civil_1900"}), mover(1, 0, 0) @ girar(y=30), .5, lleva=malla)
    (m,) = [n.matriz for n in r if n.malla is malla]
    assert .6 < m[1, 3] < 1.4 and np.hypot(m[0, 3] - 1, m[2, 3]) < .7


def test_un_grupo_no_son_clones():
    g = personajes.grupo({"traje": "obrero_1960", "grupo": 5})
    assert len(g) == 5 and len({(p.piel, p.pelo, p.abrigo) for p in g}) == 5


def test_un_traje_o_dato_desconocido_se_rechaza():
    with pytest.raises(ValueError, match="astronauta"):
        personajes.crear({"traje": "astronauta"})
    with pytest.raises(ValueError, match="sombrilla"):
        personajes.crear({"traje": "civil_1900", "sombrilla": 1})


def test_el_mapa_pone_todos_los_puntos_sobre_la_mesa_con_el_norte_arriba():
    puntos = {"Pauillac": [45.2, -0.75], "Valparaíso": [-33.04, -71.63]}
    proy, _ = escenarios.encuadre(list(puntos.values()))
    assert all(max(map(abs, proy(*p))) < .75 for p in puntos.values())
    proy, _ = escenarios.encuadre([[-53.16, -70.91], [-61.1, -55.2]])
    assert proy(-50, -70)[1] < proy(-60, -70)[1] and proy(-55, -75)[0] < proy(-55, -60)[0]


def test_el_mapa_levanta_la_tierra_y_hunde_el_mar():
    santiago, pacifico = (-33.4, -70.6), (-33.4, -78.)
    usados = (santiago, (-36.8, -73.))
    proy, _ = escenarios.encuadre(usados)
    d = escenarios._relieve(usados).datos[:, :3]
    alto = lambda p: d[np.hypot(d[:, 0] - proy(*p)[0], d[:, 2] - proy(*p)[1]) < .06][:, 1].max()
    assert alto(santiago) > alto(pacifico) + .02


def test_la_ruta_del_mapa_avanza():
    puntos = {"A": [-53.16, -70.91], "B": [-61.1, -55.2]}
    antes, _ = escenarios.mapa(.1, puntos, ["A", "B"])
    despues, rotulos = escenarios.mapa(1., puntos, ["A", "B"])
    assert len(antes) < len(despues) and [r[0] for r in rotulos] == ["A", "B"]


# ---------- Motor ----------

def test_la_luz_da_sombra(motor):
    amb = Ambiente(sol_dir=(0, 1, .01), sol=(2, 2, 2), densidad=0., nubes=0.)
    cam = Camara((0, 6, .01), (0, 0, 0), 40, 6, 0.)
    piso = Malla().relieve(lambda x, z: x * 0, -5, 5, -5, 5, 2, 2, 0x808080, 0)
    techo = Malla().caja(.0, 1., 0, .8, .1, .8, 0x808080)
    libre = pintar(motor, [Nodo(piso, np.eye(4))], amb, cam)
    tapado = pintar(motor, [Nodo(piso, np.eye(4)), Nodo(techo, mover(0, 0, 0))], amb._replace(sol_dir=(.7, .7, 0)), cam)
    assert libre[160, 90].sum() > 1.3 * tapado[:, :80].sum(-1).min()


def test_proyectar_coincide_con_lo_que_se_pinta(motor):
    cam = Camara((.5, 1.5, 4), (0, 1, 0), 40, 4, 0.)
    punto = np.array([.4, 1.4, .2])
    luz = Malla().bola(*punto, .05, tinte=0xFFFFFF, mat=5, brillo=9.)
    img = pintar(motor, [Nodo(luz, np.eye(4))], NADA._replace(sol=(0, 0, 0), horizonte=(0, 0, 0), cielo=(0, 0, 0)), cam).sum(-1)
    fila, col = np.unravel_index(img.argmax(), img.shape)
    (x, y, _), = proyectar(cam, 180 / 320, [punto])
    assert abs((x + 1) * 90 - col) < 6 and abs((1 - y) * 160 - fila) < 6


def test_el_ruido_es_repetible_y_queda_entre_cero_y_uno():
    x, z = np.meshgrid(np.linspace(-9, 9, 50), np.linspace(-9, 9, 50))
    a = ruido(x, z, 3)
    assert (a == ruido(x, z, 3)).all() and 0 <= a.min() < a.max() <= 1
