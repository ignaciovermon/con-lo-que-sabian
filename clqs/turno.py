"""GitHub lanza las tareas programadas con horas de atraso y se salta algunas. Por eso cada una tiene muchos intentos al día
y aquí se decide cuáles valen. Solo usa la biblioteca estándar: corre antes de instalar nada, para no gastar minutos."""
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import datos

DESDE = {"preparar": 8, "reporte": 9}  # hora de Chile, una vez al día
PUBLICAR = (12, 16, 20)  # un video desde cada una de estas horas
SEPARACION = timedelta(minutes=90)  # si varios intentos llegan juntos, los videos no salen pegados


def ahora():
    return datetime.now(ZoneInfo("America/Santiago"))


def dia(momento):
    """El día de trabajo termina a las 3:00: un intento atrasado hasta la madrugada todavía salva el de ayer."""
    return (momento - timedelta(hours=3)).date().isoformat()


def _hora(momento):
    return momento.hour + (24 if momento.hour < 3 else 0)


def _publicaciones(estado, momento):
    fechas = [datetime.fromisoformat(f).astimezone(momento.tzinfo) for f in estado.get("publicaciones", [])]
    return [f for f in fechas if dia(f) == dia(momento)]


def hay_trabajo(estado, momento):
    """Un guion aprobado, una votación que ya cerró o un video que no salió en ninguna red."""
    for e in estado["episodios"].values():
        ultima = e["piezas"][-1] if e["piezas"] else None
        if e["estado"] == "aprobado" or (ultima and e["estado"] != "descartado" and not any(v != "en_curso" for v in ultima["ids"].values())):
            return True
        if e["estado"] == "parte_1_publicada" and momento - datetime.fromisoformat(ultima["fecha"]) >= timedelta(hours=datos.CONFIG["horas_votacion"]):
            return True
    return False


def toca(tarea, momento):
    estado = datos.leer_estado()
    if tarea in DESDE:
        return _hora(momento) >= DESDE[tarea] and estado.get("hechas", {}).get(tarea) != dia(momento)
    hechas = _publicaciones(estado, momento)
    return (len(hechas) < sum(h <= _hora(momento) for h in PUBLICAR)
            and all(momento - f >= SEPARACION for f in hechas) and hay_trabajo(estado, momento))


def anotar(tarea, momento=None):
    momento = momento or ahora()
    estado = datos.leer_estado()
    if tarea == "publicar":
        estado["publicaciones"] = [f.isoformat(timespec="seconds") for f in [*_publicaciones(estado, momento), momento]]
    else:
        estado.setdefault("hechas", {})[tarea] = dia(momento)
    datos.guardar_estado(estado)


if __name__ == "__main__":
    print("toca=" + ("si" if toca(sys.argv[1], ahora()) else "no"))
