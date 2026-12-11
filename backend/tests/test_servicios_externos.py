from __future__ import annotations

import urllib.error

import pytest

import agentes
import inteligencia
import orquestador
from conftest import CONSULTA_VALIDA

MUSEO_DEL_ORO = (4.6019, -74.0721)
MUSEO_BOTERO = (4.5967, -74.0730)


def _falla_http(codigo):
    def fallar(url, payload):
        raise urllib.error.HTTPError(url, codigo, "error simulado", {}, None)

    return fallar


@pytest.mark.parametrize(
    ("codigo", "motivo"),
    [
        (400, "OpenRouteService respondió HTTP 400"),
        (401, "clave inválida o sin permiso"),
        (403, "clave inválida o sin permiso"),
        (404, "OpenRouteService respondió HTTP 404"),
        (410, "URL del servicio obsoleta"),
        (429, "límite de cuota excedido"),
        (500, "OpenRouteService respondió HTTP 500"),
    ],
)
def test_ors_errores_http_se_convierten_en_estimacion(monkeypatch, codigo, motivo):
    monkeypatch.setenv("ORS_API_KEY", "clave-de-prueba")
    monkeypatch.setattr(inteligencia, "_solicitar_ors", _falla_http(codigo))

    resultado = inteligencia.calcular_ruta(MUSEO_DEL_ORO, MUSEO_BOTERO, "foot-walking")

    assert resultado["estado"] == "estimado"
    assert motivo in resultado["motivo"]
    assert resultado["distancia_km"] > 0
    assert resultado["duracion_min"] > 0


@pytest.mark.parametrize(
    "error",
    [
        TimeoutError("timed out"),
        urllib.error.URLError(TimeoutError("timed out")),
    ],
)
def test_ors_timeout_se_convierte_en_estimacion(monkeypatch, error):
    monkeypatch.setenv("ORS_API_KEY", "clave-de-prueba")

    def fallar(url, payload):
        raise error

    monkeypatch.setattr(inteligencia, "_solicitar_ors", fallar)

    resultado = inteligencia.calcular_ruta(MUSEO_DEL_ORO, MUSEO_BOTERO)
    assert resultado["estado"] == "estimado"
    assert resultado["motivo"] == "tiempo agotado"


def test_ors_sin_clave_usa_haversine_sin_excepcion(monkeypatch):
    monkeypatch.delenv("ORS_API_KEY", raising=False)

    resultado = inteligencia.calcular_ruta(MUSEO_DEL_ORO, MUSEO_BOTERO)
    assert resultado["estado"] == "estimado"
    assert "ORS_API_KEY no configurada" in resultado["motivo"]


def test_ors_5xx_tambien_afecta_a_matriz(monkeypatch):
    monkeypatch.setenv("ORS_API_KEY", "clave-de-prueba")
    monkeypatch.setattr(inteligencia, "_solicitar_ors", _falla_http(503))

    resultados = inteligencia.calcular_distancias(
        MUSEO_DEL_ORO,
        [MUSEO_BOTERO],
        "foot-walking",
    )
    assert len(resultados) == 1
    assert resultados[0]["estado"] == "estimado"
    assert "HTTP 503" in resultados[0]["motivo"]


def test_nominatim_caido_el_flujo_continua(client, monkeypatch):
    def nominatim_caido(url):
        raise urllib.error.URLError("servicio caído")

    monkeypatch.setattr(inteligencia, "_solicitar_nominatim", nominatim_caido)
    diagnostico = agentes.analista_demo(CONSULTA_VALIDA)
    diagnostico["herramientas"] = ["geocodificar", "lugares", "ruta"]
    diagnostico["consulta_geocodificacion"] = "Dirección de prueba sin coincidencias"
    monkeypatch.setattr(
        orquestador,
        "ejecutar_analista",
        lambda *args, **kwargs: dict(diagnostico),
    )

    respuesta = client.post("/api/analyze", json=CONSULTA_VALIDA)
    assert respuesta.status_code == 200, respuesta.text
    datos = respuesta.json()

    assert datos["fuentes"]["geocodificar"]["estado"] == "error"
    assert any(
        paso.get("tipo") == "herramienta"
        and paso.get("nombre") == "geocodificar"
        and paso.get("estado") == "error"
        for paso in datos["traza"]
    )
    assert datos["analysis"]["lugares_sugeridos"]


def test_open_meteo_caido_genera_plan_sin_clima(client, monkeypatch):
    def clima_caido(*args, **kwargs):
        raise urllib.error.URLError("sin conexión")

    monkeypatch.setattr("urllib.request.urlopen", clima_caido)
    diagnostico = agentes.analista_demo(CONSULTA_VALIDA)
    diagnostico["herramientas"] = ["clima", "lugares", "ruta"]
    monkeypatch.setattr(
        orquestador,
        "ejecutar_analista",
        lambda *args, **kwargs: dict(diagnostico),
    )

    respuesta = client.post("/api/analyze", json=CONSULTA_VALIDA)
    assert respuesta.status_code == 200, respuesta.text
    datos = respuesta.json()

    assert datos["analysis"]["lugares_sugeridos"]
    assert datos["fuentes"].get("clima") is None
    assert any(
        paso.get("nombre") == "clima" and paso.get("estado") == "error"
        for paso in datos["traza"]
    )


def test_sin_gemini_usa_demo_y_lo_registra(client):
    respuesta = client.post("/api/analyze", json=CONSULTA_VALIDA)
    assert respuesta.status_code == 200, respuesta.text
    datos = respuesta.json()

    assert datos["mode"] == "demo"
    assert datos["traza"][0]["tipo"] == "decision_orquestador"
    assert datos["traza"][0]["nombre"] == "seleccionar_motor"
    assert "demo" in datos["traza"][0]["resultado"]


def test_gemini_caido_hace_fallback_y_lo_registra(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "clave-falsa-de-prueba")

    def gemini_caido(*args, **kwargs):
        raise RuntimeError("Gemini no disponible")

    monkeypatch.setattr(agentes, "generar", gemini_caido)

    respuesta = client.post("/api/analyze", json=CONSULTA_VALIDA)
    assert respuesta.status_code == 200, respuesta.text
    datos = respuesta.json()

    assert datos["mode"] == "demo"
    assert datos["traza"][0]["nombre"] == "fallback_modo_demo"
    assert datos["traza"][0]["estado"] == "error"
    assert "Gemini" in datos.get("warning", "")
    assert datos["analysis"]["lugares_sugeridos"]

def test_geocodificar_zona_conocida_no_usa_nominatim(monkeypatch):
    def nominatim_no_debe_llamarse(url):
        raise AssertionError("Una zona del dataset no debe consultar Nominatim")

    monkeypatch.setattr(inteligencia, "_solicitar_nominatim", nominatim_no_debe_llamarse)

    resultado = inteligencia.geocodificar_lugar("La Candelaria")

    assert resultado["estado"] == "ok"
    assert resultado["fuente"] == "Dataset propio Mapa Rolo (centroide de zona)"