"""Órdenes: python -m clqs preparar | publicar | semanal | compilar | comprobar | dibujos ID | render ID PARTE [A B] (PARTE puede ser saga)"""
import argparse
import logging
import os
import sys

from . import animacion, datos, flujo, montaje, telegram
from .red import limpiar
from .votos import elegir_rama


def comprobar():
    """Prueba cada clave sin publicar nada."""
    from . import guion, redes  # noqa: F401
    from .redes import instagram, youtube
    pruebas = {
        "Telegram": lambda: telegram.enviar("Prueba de conexión correcta.") or "mensaje enviado",
        "YouTube": youtube.comprobar, "Instagram": instagram.comprobar,
        # Al final y con menos espera: con alta demanda tarda, y no debe retrasar las otras.
        "Gemini": lambda: "responde " + guion.llamar_gemini(
            'Devuelve exactamente este JSON: {"ok": true}', intentos=2, timeout=90).strip()[:40]}
    bien = True
    for nombre, prueba in pruebas.items():
        try:
            print(f"BIEN   {nombre}: {prueba()}", flush=True)
        except Exception as e:
            bien = False
            falta = f"falta el secreto {e}" if isinstance(e, KeyError) else limpiar(str(e))[:300]
            print(f"FALLA  {nombre}: {falta}", flush=True)
    return 0 if bien else 1


def render(id_, parte, a, b):
    from collections import Counter
    ficha, ep = datos.fichas()[id_], datos.episodio(id_)
    pieza = {"parte": parte}
    if parte != "parte_1":
        votos = Counter(A=a, B=b)
        elegida, apertura, pct = elegir_rama(votos, ficha["opcion_real"])
        if parte not in (elegida, "saga"):
            sys.exit(f"Con A {a} y B {b} corresponde {elegida}")
        pieza |= {"parte": elegida, "apertura": apertura, "pct": pct, "votos": dict(votos)}
    salida = datos.RAIZ / "salida" / f"{id_}-{parte}.mp4"
    if parte == "saga":
        dur = montaje.renderizar_largo(ep, ficha, pieza, salida, 1)
    else:
        dur = montaje.renderizar(ep, ficha, pieza, salida)
    print(f"{salida} ({dur:.1f} s)")
    return 0


def main():
    p = argparse.ArgumentParser(prog="clqs")
    sub = p.add_subparsers(dest="orden", required=True)
    for o in ("preparar", "atender", "publicar", "semanal", "compilar", "comprobar", "foto"):
        sub.add_parser(o)
    sub.add_parser("dibujos").add_argument("id")
    r = sub.add_parser("render")
    r.add_argument("id")
    r.add_argument("parte", choices=["parte_1", "parte_2_real", "parte_2_alternativa", "saga"])
    r.add_argument("votos", nargs="*", type=int, default=[0, 0])
    x = p.parse_args()
    (datos.RAIZ / "salida").mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(datos.RAIZ / "salida" / "registro.log", encoding="utf-8")])
    if x.orden == "comprobar":
        return comprobar()
    if x.orden == "foto":
        telegram.poner_foto(datos.RAIZ / "marca/perfil.jpg")
        telegram.poner_menu()
        return 0
    if x.orden == "dibujos":
        print(animacion.hoja(datos.episodio(x.id), datos.fichas()[x.id], datos.RAIZ / "salida" / f"{x.id}.jpg"))
        return 0
    if x.orden == "render":
        return render(x.id, x.parte, *(x.votos + [0, 0])[:2])
    try:
        getattr(flujo, x.orden)(flujo.Servicios())
        return 0
    except Exception as e:
        logging.getLogger("clqs").exception("La tarea %s se detuvo", x.orden)
        if "TELEGRAM_BOT_TOKEN" in os.environ:
            try:
                telegram.enviar(f"La tarea {x.orden} se detuvo: {limpiar(repr(e))[:800]}")
            except Exception:
                pass
        return 1


if __name__ == "__main__":  # los procesos que dibujan vuelven a importar este archivo
    sys.exit(main())
