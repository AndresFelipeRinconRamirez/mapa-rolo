from __future__ import annotations

import importlib
import os
import sys
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

# Debe configurarse antes de importar main/almacen. Así la colección de pytest
# nunca abre la base real, incluso si el entorno de desarrollo tiene claves.
_BASE_SEGURA = Path(tempfile.mkdtemp(prefix="maparolo-pytest-")) / "coleccion.sqlite3"
os.environ["MAPAROLO_DB"] = str(_BASE_SEGURA)
os.environ["GEMINI_API_KEY"] = ""
os.environ["ORS_API_KEY"] = ""

import almacen  # noqa: E402
import inteligencia  # noqa: E402
import main as main_module  # noqa: E402

CONSULTA_VALIDA = {
    "subject": "Plan con mi pareja en La Candelaria",
    "description": (
        "Quiero un plan con mi pareja por La Candelaria; nos gustan los museos y la historia. "
        "Tengo un presupuesto de $ 80.000 COP y 4 horas disponibles."
    ),
}

CONSULTA_INSUFICIENTE = {
    "subject": "Quiero un plan",
    "description": "Quiero un plan para mi viaje.",
}

CONSULTA_CONTRADICTORIA = {
    "subject": "Plan económico y de lujo en La Candelaria",
    "description": (
        "Quiero un plan económico y de lujo con museos e historia en La Candelaria, "
        "presupuesto de 50.000 COP y 4 horas disponibles."
    ),
}

CONSULTA_FUERA_DE_ALCANCE = {
    "subject": "Ayuda con mi servidor",
    "description": "Necesito configurar un servidor y una base de datos para mi proyecto.",
}


@pytest.fixture(autouse=True)
def sin_servicios_reales(monkeypatch):
    """Por defecto, todas las pruebas trabajan en modo demo y sin ORS."""

    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("ORS_API_KEY", "")
    monkeypatch.delenv("ORS_BASE_URL", raising=False)


@pytest.fixture()
def db_path(tmp_path, monkeypatch):
    ruta = tmp_path / "maparolo-pruebas.sqlite3"
    assert ruta != almacen.DB
    monkeypatch.setenv("MAPAROLO_DB", str(ruta))
    almacen.iniciar()
    return ruta


@pytest.fixture()
def client(db_path):
    with TestClient(main_module.app) as cliente:
        yield cliente


@pytest.fixture()
def lugar_dataset():
    """Un lugar real del CSV, sin red, para pruebas deterministas."""

    lugares = inteligencia.consultar_lugares(["museos"], localidad="Santa Fe")
    assert lugares
    return dict(lugares[0])


def reiniciar_aplicacion():
    """Simula un reinicio recargando la app con la misma base configurada."""

    importlib.reload(main_module)
    return TestClient(main_module.app)


def crear_reporte_valido(client):
    respuesta = client.post("/api/analyze", json=CONSULTA_VALIDA)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()
