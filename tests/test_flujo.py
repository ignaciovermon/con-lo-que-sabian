import json
from datetime import datetime, timedelta, timezone

import pytest

from clqs import datos, flujo
from clqs.red import ErrorRed
from clqs.redes import PublicacionDudosa

ID = "yelcho-1916"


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
def s(proyecto, ep, monkeypatch):
    monkeypatch.setitem(datos.CONFIG, "aprobacion", "manual")
    monkeypatch.setitem(datos.CONFIG, "reserva_aprobados", 3)
    for i in datos.fichas():  # guiones ya escritos por Claude
        datos.guardar(f"datos/episodios/{i}.json", {**ep, "id": i})

    def renderizar(ep, ficha, pieza, salida):
        s.renders.append(dict(pieza))
        return 40.0
    s = flujo.Servicios(
        bot=Bot(), redes={"youtube": Red("youtube"), "instagram": Red("instagram")}, renderizar=renderizar,
        hoja=lambda ep, ficha, salida: salida, persistir=lambda m: None)
    s.renders = []
    return s


def aprobar_uno(s):
    flujo.preparar(s)
    s.bot.cola = [{"accion": "aprobar", "id": ID, "version": 1}]


def reescribir(id_=ID):
    ep = datos.episodio(id_)
    ep["parte_1"]["escenas"][0]["texto_voz"] += " Hoy."
    datos.guardar(f"datos/episodios/{id_}.json", ep)


def envejecer(horas):
    e = datos.leer_estado()
    p = e["episodios"][ID]["piezas"][-1]
    p["fecha"] = (datetime.now(timezone.utc) - timedelta(hours=horas)).isoformat()
    datos.guardar_estado(e)


def test_preparar_manda_a_revisar_los_guiones_escritos(s):
    flujo.preparar(s)
    e = datos.leer_estado()["episodios"]
    assert e[ID]["estado"] == "en_revision" and datos.episodio(ID)
    assert s.bot.botones[0] or any(s.bot.botones)
    t = "\n".join(s.bot.textos)
    assert f"ID: {ID}" in t and datos.fichas()[ID]["fuentes"][0]["url"] in t


def test_preparar_nunca_usa_un_suceso_sin_segunda_fuente(s):
    fichas = datos.leer("datos/sucesos.json")
    fichas[0]["estado"] = "falta_segunda_fuente"
    datos.guardar("datos/sucesos.json", fichas)
    for _ in range(5):
        flujo.preparar(s)
    assert fichas[0]["id"] not in datos.leer_estado()["episodios"]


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
    reescribir()
    flujo.preparar(s)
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
    assert s.renders[-1]["parte"] == "parte_2_real" and s.renders[-1]["votos"] == {"A": 12, "B": 6} and s.renders[-1]["apertura"] == "ganadora"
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


def test_descartar(s):
    flujo.preparar(s)
    s.bot.cola = [{"accion": "descartar", "id": ID, "version": 1}]
    flujo.preparar(s)
    assert datos.leer_estado()["episodios"][ID]["estado"] == "descartado"


def test_copia_para_cada_red(ep, ficha):
    c = flujo.copia(ep, ficha, {"parte": "parte_2_alternativa"}, "instagram", None)
    assert "hipotétic" in c["descripcion"] and "IA" in c["descripcion"] and c["titulo"] == ep["seo_y_copy"]["titulo_parte_2"]
    y = flujo.copia(ep, ficha, {"parte": "parte_1"}, "youtube", None)
    assert ficha["fuentes"][0]["url"] in y["descripcion"]


def test_semanal_resume_los_tres_indicadores(s):
    aprobar_uno(s)
    flujo.publicar(s)
    s.redes["youtube"].metricas = lambda ids, a, b: {ids[0]: {"vistas": 900, "segundos": 25, "porcentaje": 68.0, "seguidores": 4}}
    s.redes["instagram"].metricas = lambda ids, a, b: (_ for _ in ()).throw(ErrorRed("sin permiso"))
    flujo.semanal(s)
    t = s.bot.textos[-1]
    assert "900" in t and "25" in t and "68" in t and "sin permiso" in t


def test_la_revision_trae_la_hoja_de_dibujos_y_numera_las_escenas(s, ep):
    flujo.preparar(s)
    t = "\n".join(s.bot.textos)
    total = sum(len(ep[p]["escenas"]) for p in ("parte_1", "parte_2_real", "parte_2_alternativa"))
    assert s.bot.fotos and f"\n{total}. " in t and "/imagen" not in t


def test_la_copia_de_un_futuro_no_lo_presenta_como_hecho(ep, ficha):
    f = {**ficha, "tipo": "futuro"}
    for parte in ("parte_1", "parte_2_real", "parte_2_alternativa"):
        t = flujo.copia(ep, f, {"parte": parte}, "youtube", None)["descripcion"]
        assert "no es una predicción" in t and "pasó de verdad" not in t


def test_la_copia_declara_los_dibujos(ep, ficha):
    assert "dibujos animados" in flujo.copia(ep, ficha, {"parte": "parte_1"}, "tiktok", None)["descripcion"]


def test_atender_aplica_los_botones_sin_escribir_ni_publicar(s):
    aprobar_uno(s)
    antes = datos.leer_estado()["episodios"].keys()
    flujo.atender(s)
    assert datos.leer_estado()["episodios"][ID]["estado"] == "aprobado"
    assert datos.leer_estado()["episodios"].keys() == antes and not s.redes["youtube"].subidos


def test_el_guion_avisa_cuando_se_leen_los_botones(s):
    flujo.preparar(s)
    assert any("queda guardado" in t for t in s.bot.textos)


def test_aprobar_por_escrito_vale_si_hay_un_solo_guion(s):
    estado = {"telegram_offset": 0, "episodios": {ID: {"estado": "en_revision", "version": 1, "piezas": []}}}
    datos.guardar_estado(estado)
    s.bot.cola = [{"accion": "aprobar", "id": None, "version": None}]
    flujo.atender(s)
    assert datos.leer_estado()["episodios"][ID]["estado"] == "aprobado"


def test_aprobar_por_escrito_con_varios_guiones_pide_el_boton(s):
    flujo.preparar(s)
    s.bot.cola = [{"accion": "aprobar", "id": None, "version": None}]
    flujo.atender(s)
    assert all(e["estado"] == "en_revision" for e in datos.leer_estado()["episodios"].values())
    assert "botón" in s.bot.textos[-1]


def pedir(s, *acciones):
    s.bot.cola = list(acciones)
    flujo.atender(s)
    return s.bot.textos[-1]


def tema(texto):
    return {"accion": "tema", "texto": texto}


def test_temas_muestra_solo_las_historias_libres(s):
    flujo.preparar(s)
    t = pedir(s, {"accion": "temas"})
    libres = flujo.disponibles(datos.leer_estado()["episodios"])
    assert all(f["titulo"] in t for f in libres)
    assert datos.fichas()[ID]["titulo"] not in t and "Titanic" not in t


def test_tema_pasa_adelante_y_se_escribe_aunque_la_reserva_este_llena(s):
    flujo.preparar(s)
    assert "Rancagua" in pedir(s, tema("rancágua"))
    flujo.preparar(s)
    e = datos.leer_estado()
    assert e["episodios"]["rancagua-1814"]["estado"] == "en_revision"
    assert len(e["episodios"]) == datos.CONFIG["reserva_aprobados"] + 1


def test_el_tema_pedido_se_publica_antes_que_los_demas_aprobados(s):
    pedir(s, tema("rancagua"))
    flujo.preparar(s)
    s.bot.cola = [{"accion": "aprobar", "id": i, "version": 1} for i in (ID, "rancagua-1814")]
    flujo.publicar(s)
    e = datos.leer_estado()
    assert e["episodios"]["rancagua-1814"]["estado"] == "parte_1_publicada" and e["episodios"][ID]["estado"] == "aprobado"
    assert e["cola"] == []


def test_el_ultimo_tema_pedido_es_el_primero(s):
    pedir(s, tema("rancagua"), tema("winnipeg"), tema("rancagua"))
    assert datos.leer_estado()["cola"] == ["rancagua-1814", "winnipeg-1939"]


def test_un_tema_ya_aprobado_tambien_puede_pasar_adelante(s):
    aprobar_uno(s)
    flujo.atender(s)
    assert "aprobado" in pedir(s, tema("yelcho"))
    assert datos.leer_estado()["cola"] == [ID]


@pytest.mark.parametrize("texto, dice", [("dinosaurios", "/idea"), ("el", "varias"), ("titanic", "/idea")])
def test_tema_que_no_existe_o_es_ambiguo_no_cambia_nada(s, texto, dice):
    assert dice in pedir(s, tema(texto))
    assert not datos.leer_estado().get("cola")


def test_tema_ya_publicado_no_se_repite(s):
    aprobar_uno(s)
    flujo.publicar(s)
    assert "ya se publicó" in pedir(s, tema("yelcho"))
    assert not datos.leer_estado().get("cola")


def test_idea_se_guarda_sin_escribir_ningun_guion(s):
    assert "fuentes" in pedir(s, {"accion": "idea", "texto": "Terremoto de Valdivia"})
    e = datos.leer_estado()
    assert e["ideas"][0]["texto"] == "Terremoto de Valdivia"
    assert "Terremoto de Valdivia" in pedir(s, {"accion": "temas"})


def test_descartar_un_tema_lo_saca_de_la_cola(s):
    pedir(s, tema("yelcho"))
    flujo.preparar(s)
    pedir(s, {"accion": "descartar", "id": ID, "version": 1})
    assert datos.leer_estado()["cola"] == []


def test_un_cambio_pedido_frena_el_guion_hasta_que_claude_lo_reescribe(s):
    aprobar_uno(s)
    flujo.atender(s)
    assert "Claude" in pedir(s, {"accion": "corregir", "id": ID, "texto": "más corto"})
    e = datos.leer_estado()["episodios"][ID]
    assert e["estado"] == "por_corregir" and e["cambios"] == ["más corto"]
    flujo.preparar(s)
    flujo.publicar(s)
    assert not s.redes["youtube"].subidos
    reescribir()
    flujo.preparar(s)
    e = datos.leer_estado()["episodios"][ID]
    assert (e["estado"], e["version"]) == ("en_revision", 2) and not e.get("cambios")
    assert f"ID: {ID} · v2" in "\n".join(s.bot.textos)


def test_un_guion_reescrito_vuelve_a_revision_una_sola_vez(s):
    flujo.preparar(s)
    reescribir()
    flujo.preparar(s)
    flujo.preparar(s)
    assert datos.leer_estado()["episodios"][ID]["version"] == 2


def test_un_guion_ya_publicado_no_vuelve_a_revision(s):
    aprobar_uno(s)
    flujo.publicar(s)
    reescribir()
    flujo.preparar(s)
    assert datos.leer_estado()["episodios"][ID]["estado"] == "parte_1_publicada"


def test_aprobado_y_luego_reescrito_no_sale_sin_revisar(s):
    aprobar_uno(s)
    flujo.atender(s)
    reescribir()
    flujo.publicar(s)
    assert not s.redes["youtube"].subidos


def test_sin_guion_escrito_se_salta_y_avisa(s):
    for f in list(datos.fichas()):
        if f != ID:
            (datos.RAIZ / f"datos/episodios/{f}.json").unlink()
    flujo.preparar(s)
    assert list(datos.leer_estado()["episodios"]) == [ID]
    assert "Claude" in s.bot.textos[-1]


class TikTok(Red):
    comentarios = metricas = None  # Buffer solo publica


@pytest.fixture
def tt(s):
    s.redes["tiktok"] = TikTok("tiktok")
    return s.redes["tiktok"]


def test_con_tiktok_automatico_no_manda_el_archivo(s, tt):
    aprobar_uno(s)
    flujo.publicar(s)
    assert len(tt.subidos) == 1 and not s.bot.videos
    envejecer(24)
    flujo.publicar(s)
    assert len(tt.subidos) == 2 and datos.leer_estado()["episodios"][ID]["estado"] == "terminado"


def test_si_no_se_sabe_si_salio_en_tiktok_llega_el_archivo_y_no_se_repite(s, tt):
    aprobar_uno(s)
    tt.fallo = PublicacionDudosa("sin respuesta")
    flujo.publicar(s)
    assert len(s.bot.videos) == 1 and "sin respuesta" in s.bot.textos[-1]
    tt.fallo = None
    flujo.publicar(s)
    assert not tt.subidos


def test_si_tiktok_falla_se_reintenta_solo_en_la_siguiente_publicacion(s, tt):
    aprobar_uno(s)
    tt.fallo = ErrorRed("clave vencida", 401)
    flujo.publicar(s)
    assert not s.bot.videos and "lo reintento solo" in s.bot.textos[-1]
    tt.fallo = None
    flujo.publicar(s)
    assert len(tt.subidos) == 1 and len(s.redes["youtube"].subidos) == 1
    assert datos.leer_estado()["episodios"][ID]["piezas"][0]["ids"]["tiktok"] == "tiktok1"


def test_al_tercer_fallo_de_tiktok_manda_el_archivo_y_deja_de_insistir(s, tt):
    aprobar_uno(s)
    tt.fallo = ErrorRed("clave vencida", 401)
    for _ in range(3):
        flujo.publicar(s)
    assert len(s.bot.videos) == 1
    tt.fallo = None
    flujo.publicar(s)  # el archivo ya se entregó: pudo subirse a mano
    assert not tt.subidos


def publicadas_sin_tiktok(s):
    """Las dos partes salieron antes de conectar TikTok, con el archivo por Telegram."""
    aprobar_uno(s)
    flujo.publicar(s)
    envejecer(24)
    flujo.publicar(s)
    s.renders.clear()
    s.redes["tiktok"] = TikTok("tiktok")
    return s.redes["tiktok"]


def test_ponerse_al_dia_sube_a_tiktok_lo_que_falta_en_orden_y_nada_mas(s):
    tt = publicadas_sin_tiktok(s)
    flujo.sincronizar(s)
    seo = datos.episodio(ID)["seo_y_copy"]
    assert [t for t, _ in tt.subidos] == [seo["titulo_parte_1"], seo["titulo_parte_2"]]
    assert len(s.redes["youtube"].subidos) == len(s.redes["instagram"].subidos) == 2
    flujo.sincronizar(s)
    assert len(tt.subidos) == 2


def test_ponerse_al_dia_respeta_el_maximo_y_usa_el_archivo_ya_publicado(s):
    tt = publicadas_sin_tiktok(s)
    (datos.RAIZ / "salida").mkdir(exist_ok=True)
    (datos.RAIZ / f"salida/{ID}-parte_1.mp4").write_bytes(b"x")
    flujo.sincronizar(s, 1)
    assert len(tt.subidos) == 1 and not s.renders


def test_ponerse_al_dia_tambien_sube_a_facebook_aunque_tiktok_falle(s):
    tt = publicadas_sin_tiktok(s)
    fb = s.redes["facebook"] = TikTok("facebook")
    tt.fallo = ErrorRed("clave vencida", 401)
    assert flujo.sincronizar(s) is False
    piezas = datos.leer_estado()["episodios"][ID]["piezas"]
    assert [p["ids"]["facebook"] for p in piezas] == ["facebook1", "facebook2"] and len(s.renders) == 2
    assert [p.get("fallos_tiktok") for p in piezas] == [1, None]


def test_si_facebook_falla_el_video_sale_en_las_demas_y_se_reintenta(s, tt):
    fb = s.redes["facebook"] = TikTok("facebook")
    aprobar_uno(s)
    fb.fallo = ErrorRed("caído", 503)
    flujo.publicar(s)
    assert len(tt.subidos) == 1 and not s.bot.videos and "lo reintento solo" in s.bot.textos[-1]
    fb.fallo = None
    flujo.publicar(s)
    assert len(fb.subidos) == 1 and len(tt.subidos) == 1


def test_si_instagram_falla_se_pone_al_dia_sin_gastar_el_turno_y_queda_en_el_registro(s, caplog):
    aprobar_uno(s)
    ig = s.redes["instagram"]
    ig.fallo = ErrorRed("video rechazado", 400)
    flujo.publicar(s)
    assert "video rechazado" in caplog.text and "lo reintento solo" in s.bot.textos[-1]
    ig.fallo = None
    envejecer(24)
    flujo.publicar(s)
    piezas = datos.leer_estado()["episodios"][ID]["piezas"]
    assert [p["ids"]["instagram"] for p in piezas] == ["instagram1", "instagram2"]


def test_ponerse_al_dia_se_detiene_si_tiktok_falla(s):
    tt = publicadas_sin_tiktok(s)
    tt.fallo = ErrorRed("clave vencida", 401)
    assert flujo.sincronizar(s) is False
    piezas = datos.leer_estado()["episodios"][ID]["piezas"]
    assert [p.get("fallos_tiktok") for p in piezas] == [1, None]


def test_el_semanal_no_pide_datos_a_una_red_que_no_los_da(s, tt):
    aprobar_uno(s)
    flujo.publicar(s)
    for r in ("youtube", "instagram"):
        s.redes[r].metricas = lambda ids, a, b: {}
    flujo.semanal(s)
    assert "TIKTOK" not in s.bot.textos[-1]


def test_tiktok_solo_se_usa_si_esta_la_clave(monkeypatch):
    monkeypatch.setenv("BUFFER_API_KEY", "")
    assert list(flujo.Servicios().redes) == ["youtube", "instagram"]
    monkeypatch.setenv("BUFFER_API_KEY", "x")
    assert list(flujo.Servicios().redes) == ["youtube", "instagram", "tiktok", "facebook"]


def test_votos_abiertos_muestra_lo_leido_en_cada_red(s):
    aprobar_uno(s)
    flujo.publicar(s)
    s.redes["youtube"].votos, s.redes["instagram"].votos = ["A"], ["B", "b", "hola"]
    s.redes["instagram"].total_comentarios = lambda id_: 5
    assert flujo.votos_abiertos(s) == [f"{ID}, youtube: 1 comentarios leídos, A 1, B 0",
                                       f"{ID}, instagram: 3 comentarios leídos de 5, A 0, B 2"]


def test_no_pide_mas_guiones_si_ya_hay_varios_aprobados(s):
    eps = {f["id"]: {"estado": "aprobado", "version": 1, "creado": "", "piezas": [], "huella": flujo._huella(f["id"])} for f in flujo.disponibles({})}
    datos.guardar_estado({**datos.leer_estado(), "episodios": eps})
    flujo.preparar(s)
    assert not s.bot.textos
    for id_ in list(eps)[:-2]:
        eps[id_]["estado"] = "terminado"
    datos.guardar_estado({**datos.leer_estado(), "episodios": eps})
    flujo.preparar(s)
    assert "2 historias" in s.bot.textos[-1]


def test_mientras_una_votacion_sigue_abierta_sale_otra_historia(s):
    flujo.preparar(s)
    ids = list(datos.leer_estado()["episodios"])
    s.bot.cola = [{"accion": "aprobar", "id": i, "version": 1} for i in ids]
    flujo.publicar(s)
    flujo.publicar(s)
    e = datos.leer_estado()["episodios"]
    assert [e[i]["estado"] for i in ids] == ["parte_1_publicada", "parte_1_publicada", "aprobado"]
    envejecer(16)  # la primera votación cierra: su parte 2 va antes que otra historia
    flujo.publicar(s)
    assert datos.leer_estado()["episodios"][ID]["estado"] == "terminado" and s.renders[-1]["parte"] == "parte_2_real"


def test_una_red_que_sigue_caida_no_detiene_las_demas_historias(s):
    flujo.preparar(s)
    s.bot.cola = [{"accion": "aprobar", "id": i, "version": 1} for i in datos.leer_estado()["episodios"]]
    s.redes["instagram"].fallo = ErrorRed("token vencido", 401)
    for _ in range(3):
        flujo.publicar(s)
    assert len(s.redes["youtube"].subidos) == 3  # los reintentos no gastan turnos


@pytest.fixture
def auto(s, monkeypatch):
    monkeypatch.setitem(datos.CONFIG, "aprobacion", "automatica")
    monkeypatch.setattr(flujo, "validar", lambda ep, ficha: ([], {}))  # el guion de prueba es de una sola historia
    return s


def test_con_dos_fuentes_se_aprueba_solo_y_lo_avisa(auto):
    flujo.preparar(auto)
    assert datos.leer_estado()["episodios"][ID]["estado"] == "aprobado"
    assert "Lo aprobé" in "\n".join(auto.bot.textos) and any(b and len(b) == 1 and b[0][0] == "Descartar" for b in auto.bot.botones)
    flujo.publicar(auto)
    assert len(auto.redes["youtube"].subidos) == 1


def test_una_historia_aprobada_sola_todavia_se_puede_descartar(auto):
    flujo.preparar(auto)
    auto.bot.cola = [{"accion": "descartar", "id": ID, "version": 1}]
    flujo.atender(auto)
    assert datos.leer_estado()["episodios"][ID]["estado"] == "descartado"


def test_con_una_sola_fuente_o_con_errores_espera_a_la_persona(auto, monkeypatch):
    fichas = datos.leer("datos/sucesos.json")
    for f in fichas[0]["fuentes"]:
        f["url"] = "https://es.wikipedia.org/wiki/x"
    datos.guardar("datos/sucesos.json", fichas)
    flujo.preparar(auto)
    e = datos.leer_estado()["episodios"]
    assert e[fichas[0]["id"]]["estado"] == "en_revision" and sorted(x["estado"] for x in e.values()) == ["aprobado", "aprobado", "en_revision"]
    assert "2 fuentes" in "\n".join(auto.bot.textos)
    datos.guardar_estado({"telegram_offset": 0, "episodios": {}})
    monkeypatch.setattr(flujo, "validar", lambda ep, ficha: (["parte_1: cifra sin respaldo"], {}))
    flujo.preparar(auto)
    assert {x["estado"] for x in datos.leer_estado()["episodios"].values()} == {"en_revision"}


def test_el_canal_aprueba_solo_por_pedido_de_ignacio():
    import json
    assert json.loads((datos.RAIZ / "config.json").read_text(encoding="utf-8"))["aprobacion"] == "automatica"
