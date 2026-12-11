from __future__ import annotations

import inteligencia
import main as main_module
from conftest import crear_reporte_valido


def test_txt_y_csv_se_indexan_y_recuperan(monkeypatch, client):
    monkeypatch.setattr(
        inteligencia,
        "embedding",
        lambda texto, tarea: [1.0, 0.0, 0.0],
    )

    txt = client.post(
        "/api/documentos",
        files={
            "archivo": (
                "guia_bogota.txt",
                "La guía menciona el Museo Botero y la Plaza de Bolívar.",
                "text/plain",
            )
        },
    )
    assert txt.status_code == 200, txt.text
    assert txt.json()["fragmentos"] > 0

    csv = client.post(
        "/api/documentos",
        files={
            "archivo": (
                "lugares.csv",
                "nombre,ciudad\nMuseo Botero,Bogotá\n",
                "text/csv",
            )
        },
    )
    assert csv.status_code == 200, csv.text
    assert csv.json()["fragmentos"] > 0

    recuperados = inteligencia.recuperar("Museo Botero")
    assert recuperados
    fuentes = {fragmento["fuente"] for fragmento in recuperados}
    assert "guia_bogota.txt" in fuentes
    assert "lugares.csv" in fuentes


def test_el_chat_cita_la_fuente_recuperada(monkeypatch, client):
    monkeypatch.setattr(
        inteligencia,
        "embedding",
        lambda texto, tarea: [1.0, 0.0, 0.0],
    )
    client.post(
        "/api/documentos",
        files={
            "archivo": (
                "guia_bogota.txt",
                "El Museo Botero está en La Candelaria.",
                "text/plain",
            )
        },
    )
    reporte = crear_reporte_valido(client)
    capturado = {}

    def chat_simulado(instruccion, datos, *args, **kwargs):
        capturado["instruccion"] = instruccion
        capturado["datos"] = datos
        return "Según guia_bogota.txt, el Museo Botero está en La Candelaria. Precio: no verificado."

    monkeypatch.setattr(main_module, "generar", chat_simulado)
    respuesta = client.post(
        f"/api/chat/{reporte['id']}",
        json={"texto": "¿Qué dice la guía sobre el Museo Botero?"},
    )

    assert respuesta.status_code == 200, respuesta.text
    assert "guia_bogota.txt" in respuesta.json()["respuesta"]
    assert "no verificado" in respuesta.json()["respuesta"].lower()
    assert any(
        fragmento.get("fuente") == "guia_bogota.txt"
        for fragmento in capturado["datos"]["fuentes"]
    )


def test_formato_no_permitido_se_rechaza(client):
    respuesta = client.post(
        "/api/documentos",
        files={"archivo": ("malware.exe", b"MZ", "application/octet-stream")},
    )
    assert respuesta.status_code == 400
