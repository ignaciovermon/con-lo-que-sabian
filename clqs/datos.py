"""Lectura y escritura de datos. Todo el estado vive en archivos JSON dentro de datos/."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(os.environ.get("CLQS_RAIZ", Path(__file__).resolve().parent.parent))
CONFIG = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))


def leer(ruta, defecto=None):
    ruta = RAIZ / ruta
    if not ruta.exists():
        return defecto
    return json.loads(ruta.read_text(encoding="utf-8"))


def guardar(ruta, contenido):
    """Escribe a un temporal y renombra, para no dejar nunca un JSON a medias."""
    ruta = RAIZ / ruta
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(ruta.suffix + ".tmp")
    temporal.write_text(json.dumps(contenido, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporal.replace(ruta)


def fichas():
    return {f["id"]: f for f in leer("datos/sucesos.json", [])}


def episodio(id_):
    return leer(f"datos/episodios/{id_}.json")


def leer_estado():
    return leer("datos/estado.json", {"telegram_offset": 0, "episodios": {}})


def guardar_estado(estado):
    guardar("datos/estado.json", estado)


def ahora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def horas_desde(fecha_iso):
    return (datetime.now(timezone.utc) - datetime.fromisoformat(fecha_iso)).total_seconds() / 3600
