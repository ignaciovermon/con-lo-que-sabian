import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture
def ep():
    return json.loads((Path(__file__).parent / "episodio.json").read_text(encoding="utf-8"))


@pytest.fixture
def ficha():
    from clqs import datos
    return datos.fichas()["californian-1912"]


@pytest.fixture
def proyecto(tmp_path, monkeypatch):
    """Raíz temporal: ninguna prueba toca los datos reales."""
    import shutil
    from clqs import datos
    for carpeta in ("prompts", "fuentes"):
        shutil.copytree(datos.RAIZ / carpeta, tmp_path / carpeta)
    (tmp_path / "datos").mkdir()
    shutil.copy(datos.RAIZ / "datos/sucesos.json", tmp_path / "datos")
    # Las pruebas del flujo no dependen de qué historias estén en pausa
    copia = tmp_path / "datos/sucesos.json"
    copia.write_text(copia.read_text("utf-8").replace('"en_pausa"', '"pendiente_revision_humana"'), "utf-8")
    monkeypatch.setattr(datos, "RAIZ", tmp_path)
    return tmp_path
