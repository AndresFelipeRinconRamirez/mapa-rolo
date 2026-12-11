from __future__ import annotations

from conftest import (
    CONSULTA_CONTRADICTORIA,
    CONSULTA_FUERA_DE_ALCANCE,
    CONSULTA_INSUFICIENTE,
    CONSULTA_VALIDA,
)
from esquemas import AnalisisTuristico


def test_entrada_valida_cumple_esquema(client):
    respuesta = client.post("/api/analyze", json=CONSULTA_VALIDA)
    assert respuesta.status_code == 200, respuesta.text
    datos = respuesta.json()

    assert {"id", "analysis", "mode", "traza", "fuentes", "verificacion"} <= datos.keys()
    analisis = AnalisisTuristico.model_validate(datos["analysis"])
    assert set(AnalisisTuristico.model_fields) <= set(datos["analysis"])
    assert analisis.tipo_consulta in {"lugar", "actividad", "itinerario", "otro"}
    assert isinstance(analisis.intereses, list)
    assert analisis.informacion_suficiente is True
    assert analisis.preguntas_aclaracion == []
    assert analisis.contradicciones == []
    assert analisis.fuera_de_alcance is False
    assert isinstance(analisis.lugares_sugeridos, list) and analisis.lugares_sugeridos
    assert isinstance(analisis.tramos, list)
    assert datos["mode"] == "demo"
    assert datos["verificacion"]["aprobado"] is True


def test_informacion_insuficiente_pregunta_y_no_planifica(client):
    respuesta = client.post("/api/analyze", json=CONSULTA_INSUFICIENTE)
    assert respuesta.status_code == 200, respuesta.text
    datos = respuesta.json()
    analisis = AnalisisTuristico.model_validate(datos["analysis"])

    assert analisis.informacion_suficiente is False
    assert analisis.preguntas_aclaracion
    assert analisis.lugares_sugeridos == []
    assert analisis.tramos == []
    assert any(
        paso.get("nombre") == "solicitar_aclaracion_sin_planificar"
        for paso in datos["traza"]
    )
    assert all(paso.get("tipo") != "herramienta" for paso in datos["traza"])


def test_informacion_contradictoria_pregunta_y_no_planifica(client):
    respuesta = client.post("/api/analyze", json=CONSULTA_CONTRADICTORIA)
    assert respuesta.status_code == 200, respuesta.text
    datos = respuesta.json()
    analisis = AnalisisTuristico.model_validate(datos["analysis"])

    assert analisis.contradicciones
    assert analisis.informacion_suficiente is False
    assert analisis.lugares_sugeridos == []
    assert analisis.tramos == []
    assert any(
        paso.get("nombre") == "solicitar_aclaracion_sin_planificar"
        for paso in datos["traza"]
    )


def test_fuera_de_alcance_no_ejecuta_herramientas(client):
    respuesta = client.post("/api/analyze", json=CONSULTA_FUERA_DE_ALCANCE)
    assert respuesta.status_code == 200, respuesta.text
    datos = respuesta.json()
    analisis = AnalisisTuristico.model_validate(datos["analysis"])

    assert analisis.fuera_de_alcance is True
    assert analisis.lugares_sugeridos == []
    assert analisis.tramos == []
    assert datos["fuentes"] == {}
    assert all(paso.get("tipo") != "herramienta" for paso in datos["traza"])
    assert any(
        paso.get("nombre") == "detener_por_fuera_de_alcance"
        for paso in datos["traza"]
    )


def test_entradas_invalidas_devuelven_4xx_controlado(client):
    corta = client.post(
        "/api/analyze",
        json={"subject": "Plan", "description": "corto"},
    )
    assert 400 <= corta.status_code < 500

    imagen = client.post(
        "/api/multimodal",
        data={"subject": "Plan en Bogotá", "description": "Quiero visitar museos en Bogotá."},
        files={"imagen": ("archivo.gif", b"GIF89a", "image/gif")},
    )
    assert imagen.status_code == 400

    grande = client.post(
        "/api/documentos",
        files={
            "archivo": (
                "grande.txt",
                b"a" * (5 * 1024 * 1024 + 1),
                "text/plain",
            )
        },
    )
    assert grande.status_code == 400
