"""GitHub lanza las tareas programadas con horas de atraso. Por eso cada una tiene varios intentos al día
y aquí se decide cuál vale: el primero que llega después de la hora, y solo uno por día."""
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import datos

DESDE = {"preparar": 8, "publicar": 19}  # hora de Chile


def ahora():
    return datetime.now(ZoneInfo("America/Santiago"))


def dia(momento):
    """El día de trabajo termina a las 3:00: un intento atrasado hasta la madrugada todavía salva el de ayer."""
    return (momento - timedelta(hours=3)).date().isoformat()


def toca(tarea, momento):
    hecha = datos.leer_estado().get("hechas", {}).get(tarea)
    return (momento.hour >= DESDE[tarea] or momento.hour < 3) and hecha != dia(momento)


def anotar(tarea, momento=None):
    estado = datos.leer_estado()
    estado.setdefault("hechas", {})[tarea] = dia(momento or ahora())
    datos.guardar_estado(estado)


if __name__ == "__main__":
    print("toca=" + ("si" if toca(sys.argv[1], ahora()) else "no"))
