import json
from datetime import datetime, timedelta, timezone

import pytest

from clqs import datos, flujo
from clqs.red import ErrorRed
from clqs.redes import PublicacionDudosa

ID = "californian-1912"


class Red:
    def __init__(self, nombre):
        self.nombre, self.subidos, self.votos, self.fallo = nombre, [], [], None

    def subir(self, video, titulo, descripcion, etiquetas):
        if self.fallo:
            raise self.fallo
        self.subidos.append((titulo, descripcion))
        return f"{self.nombre}{len(self.subidos)}"

    def comentarios(self, id_):
        if self.fallo:
            raise self.fallo
        return [(self.nombre, f"p{i}", "2026-01-01", v) for i, v in enumerate(self.votos)]


class Bot:
    def __init__(self):
        self.textos, self.videos, self.fotos, self.botones, self.cola = [], [], [], [], []

    def enviar(self, texto, botones=None):
        self.textos.append(texto)
        self.botones.append(botones)

    def enviar_foto(self, ruta, texto=""):
        self.fotos.append(texto)

    def enviar_video(self, ruta, texto=""):
        self.videos.append(texto)

    def leer(self, desde):
        a, self.cola = self.cola, []
        return a, desde + len(a)


@pytest.fixture
def s(proyecto, ep):
    def escribir(ficha, correccion=None, anterior=None):
        s.guiones.append((ficha["id"], correccion))
        return {**json.loads(json.dumps(ep)), "id": ficha["id"]}

    def renderizar(ep, ficha, pieza, fotos, salida):
        s.renders.append(dict(pieza))
        return 40.0
    s = flujo.Servicios(
        bot=Bot(), redes={"youtube": Red("youtube"), "instagram": Red("instagram")}, escribir=escribir, renderizar=renderizar,
        buscador=lambda ficha: lambda consultas, usadas: {"url": f"u{len(usadas)}", "licencia": "Public domain", "autor": "Z", "titulo": consultas[0]},
        descargar=lambda foto: None, hoja=lambda claves, fotos, salida: salida, persistir=lambda m: None)
    s.guiones, s.renders = [], []
    return s


def aprobar_uno(s):
    flujo.preparar(s)
    s.bot.cola = [{"accion": "aprobar", "id": ID, "version": 1}]


def envejecer(horas):
    e = datos.leer_estado()
    p = e["episodios"][ID]["piezas"][-1]
    p["fecha"] = (datetime.now(timezone.utc) - timedelta(hours=horas)).isoformat()
    datos.guardar_estado(e)


def test_preparar_escribe_guiones_y_los_manda_a_revisar(s):
    flujo.preparar(s)
    e = datos.leer_estado()["episodios"]
    assert e[ID]["estado"] == "en_revision" and datos.episodio(ID)
    assert s.bot.botones[0] or any(s.bot.botones)
    t = "\n".join(s.bot.textos)
    assert f"ID: {ID}" in t and "titanicinquiry.org" in t


def test_preparar_nunca_usa_un_suceso_sin_segunda_fuente(s):
    for _ in range(15):
        flujo.preparar(s)
    assert "rinihue-1960" not in datos.leer_estado()["episodios"]


def test_preparar_no_acumula_guiones_sin_revisar(s):
    for _ in range(6):
        flujo.preparar(s)
    assert len(datos.leer_estado()["episodios"]) == datos.CONFIG["reserva_aprobados"]


def test_nada_se_publica_sin_aprobacion(s):
    flujo.preparar(s)
    flujo.publicar(s)
    assert not s.redes["youtube"].subidos and "aprobado" in s.bot.textos[-1]


def test_aprobar_una_version_vieja_no_vale(s):
    flujo.preparar(s)
    s.bot.cola = [{"accion": "corregir", "id": ID, "texto": "más corto"}]
    flujo.preparar(s)
    assert (ID, "más corto") in s.guiones
    s.bot.cola = [{"accion": "aprobar", "id": ID, "version": 1}]
    flujo.publicar(s)
    assert not s.redes["youtube"].subidos


def test_ciclo_completo_de_dos_dias(s):
    aprobar_uno(s)
    flujo.publicar(s)
    assert len(s.redes["youtube"].subidos) == len(s.redes["instagram"].subidos) == 1 and len(s.bot.videos) == 1
    s.redes["youtube"].votos = ["A"] * 8 + ["B"] * 2
    s.redes["instagram"].votos = ["A", "qué buen video"]
    s.bot.cola = [{"accion": "tiktok", "A": 3, "B": 4}]
    envejecer(24)
    flujo.publicar(s)
    assert s.renders[-1]["parte"] == "parte_2_alternativa" and s.renders[-1]["votos"] == {"A": 12, "B": 6} and s.renders[-1]["pct"] == 67
    assert "youtu.be/youtube1" in s.redes["youtube"].subidos[1][1]
    assert datos.leer_estado()["episodios"][ID]["estado"] == "terminado"


def test_la_parte_2_espera_a_que_haya_tiempo_de_votar(s):
    aprobar_uno(s)
    flujo.publicar(s)
    envejecer(5)
    flujo.publicar(s)
    assert len(s.redes["youtube"].subidos) == 1


def test_red_caida_se_reintenta_sin_duplicar_la_otra(s):
    aprobar_uno(s)
    s.redes["instagram"].fallo = ErrorRed("token vencido", 401)
    flujo.publicar(s)
    assert "token vencido" in "\n".join(s.bot.textos)
    s.redes["instagram"].fallo = None
    flujo.publicar(s)
    assert len(s.redes["youtube"].subidos) == 1 and len(s.redes["instagram"].subidos) == 1 and len(s.bot.videos) == 1


def test_publicacion_dudosa_no_se_repite(s):
    aprobar_uno(s)
    s.redes["instagram"].fallo = PublicacionDudosa("sin respuesta")
    flujo.publicar(s)
    s.redes["instagram"].fallo = None
    flujo.publicar(s)
    assert not s.redes["instagram"].subidos and "a mano" in "\n".join(s.bot.textos)


def test_corte_de_la_maquina_a_mitad_de_subida_no_duplica(s):
    aprobar_uno(s)
    s.redes["instagram"].fallo = KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):
        flujo.publicar(s)
    s.redes["instagram"].fallo = None
    flujo.publicar(s)
    assert len(s.redes["youtube"].subidos) == 1 and not s.redes["instagram"].subidos


def test_si_fallan_todas_el_episodio_sigue_en_la_fila(s):
    aprobar_uno(s)
    for r in s.redes.values():
        r.fallo = ErrorRed("caída", 500)
    flujo.publicar(s)
    for r in s.redes.values():
        r.fallo = None
    envejecer(24)
    flujo.publicar(s)
    assert s.renders[-1]["parte"] == "parte_1" and len(s.redes["youtube"].subidos) == 1


def test_sin_poder_leer_ningun_comentario_no_inventa_el_resultado(s):
    aprobar_uno(s)
    flujo.publicar(s)
    envejecer(24)
    for r in s.redes.values():
        r.fallo = ErrorRed("caída", 500)
    with pytest.raises(flujo.SinVotos):
        flujo.publicar(s)
    assert len(s.renders) == 1


def test_un_video_defectuoso_no_se_publica(s):
    aprobar_uno(s)

    def roto(*a):
        raise RuntimeError("Desincronizado")
    s.renderizar = roto
    with pytest.raises(RuntimeError):
        flujo.publicar(s)
    assert not s.redes["youtube"].subidos


def test_cambiar_una_foto_vuelve_a_pedir_aprobacion(s):
    aprobar_uno(s)
    flujo.preparar(s)
    s.bot.cola = [{"accion": "imagen", "id": ID, "n": 2, "consulta": "Marconi room"}]
    flujo.preparar(s)
    e = datos.leer_estado()["episodios"][ID]
    assert e["estado"] == "en_revision" and e["version"] == 2
    assert datos.leer(f"datos/imagenes/{ID}.json")["parte_1:2"]["titulo"] == "Marconi room"


def test_descartar(s):
    flujo.preparar(s)
    s.bot.cola = [{"accion": "descartar", "id": ID, "version": 1}]
    flujo.preparar(s)
    assert datos.leer_estado()["episodios"][ID]["estado"] == "descartado"


def test_un_fallo_del_guion_se_avisa_y_no_detiene_el_resto(s):
    def malo(*a, **k):
        raise flujo.GuionInvalido("7 errores")
    s.escribir = malo
    flujo.preparar(s)
    assert "7 errores" in "\n".join(s.bot.textos) and not datos.leer_estado()["episodios"]


def test_copia_para_cada_red(ep, ficha):
    c = flujo.copia(ep, ficha, {"parte": "parte_2_alternativa"}, "instagram", {}, None)
    assert "hipotétic" in c["descripcion"] and "IA" in c["descripcion"] and c["titulo"] == ep["seo_y_copy"]["titulo_parte_2"]
    y = flujo.copia(ep, ficha, {"parte": "parte_1"}, "youtube", {}, None)
    assert ficha["fuentes"][0]["url"] in y["descripcion"]


def test_semanal_resume_los_tres_indicadores(s):
    aprobar_uno(s)
    flujo.publicar(s)
    s.redes["youtube"].metricas = lambda ids, a, b: {ids[0]: {"vistas": 900, "segundos": 25, "porcentaje": 68.0, "seguidores": 4}}
    s.redes["instagram"].metricas = lambda ids, a, b: (_ for _ in ()).throw(ErrorRed("sin permiso"))
    flujo.semanal(s)
    t = s.bot.textos[-1]
    assert "900" in t and "25" in t and "68" in t and "sin permiso" in t


def test_un_guion_guardado_se_aprovecha_sin_volver_a_pedirlo(s, ep):
    datos.guardar(f"datos/episodios/{ID}.json", ep)
    flujo.preparar(s)
    assert ID not in [g[0] for g in s.guiones] and datos.leer_estado()["episodios"][ID]["estado"] == "en_revision"


def test_buscar_fotos_solo_para_un_episodio(s, ep):
    datos.guardar(f"datos/episodios/{ID}.json", ep)
    fotos = flujo.fotos(s, ID)
    assert datos.leer(f"datos/imagenes/{ID}.json") == fotos and len(fotos) == len(flujo._claves(ep))


def test_si_una_foto_no_baja_elige_la_siguiente(s, ep):
    datos.guardar(f"datos/episodios/{ID}.json", ep)

    def bajar(foto):
        if foto["url"] in ("u0", "u3"):
            raise ErrorRed("429", 429)
    s.descargar = bajar
    fotos = flujo.fotos(s, ID)
    assert len(fotos) == len(flujo._claves(ep)) and not {"u0", "u3"} & {f["url"] for f in fotos.values()}


def test_las_escenas_con_consulta_propia_eligen_antes_y_cada_parte_puede_repetir(s, ep):
    datos.guardar(f"datos/episodios/{ID}.json", ep)
    orden = []

    def buscador(ficha):
        def elegir(consultas, usadas):
            orden.append((consultas[0], len(usadas)))
            return {"url": f"u{len(usadas)}", "titulo": "t", "licencia": "Public domain", "autor": "Z"}
        return elegir
    s.buscador = buscador
    fotos = flujo.fotos(s, ID)
    assert orden[0] == ("North Atlantic chart 1912 ice", 0)  # la escena 1 no tiene consulta propia
    assert fotos["parte_1:2"]["url"] == fotos["parte_2_real:2"]["url"] == "u0"
    assert len({f["url"] for c, f in fotos.items() if c.startswith("parte_1:")}) == 9


def test_la_revision_dice_de_que_es_cada_foto(s):
    flujo.preparar(s)
    assert "Foto:" in "\n".join(s.bot.textos)
