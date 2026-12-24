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
    return datos.fichas()["yelcho-1916"]


@pytest.fixture
def proyecto(tmp_path, monkeypatch):
    """Raíz temporal: ninguna prueba toca los datos reales."""
    import shutil
    from clqs import datos
    for carpeta in ("prompts", "fuentes"):
        shutil.copytree(datos.RAIZ / carpeta, tmp_path / carpeta)
    (tmp_path / "datos").mkdir()
    shutil.copy(datos.RAIZ / "datos/sucesos.json", tmp_path / "datos")
    shutil.copy(datos.RAIZ / "datos/costa.json", tmp_path / "datos")
    monkeypatch.setattr(datos, "RAIZ", tmp_path)
    return tmp_path
