from __future__ import annotations

import main as main_module
from conftest import crear_reporte_valido


def test_chat_recibe_contexto_marca_no_verificado_y_guarda_ambos_mensajes(
    monkeypatch,
    client,
):
    reporte = crear_reporte_valido(client)
    llamadas = []

    monkeypatch.setattr(
        main_module,
        "recuperar",
        lambda texto: [
            {
                "fuente": "guia_bogota.txt",
                "texto": "El Museo Botero está en La Candelaria.",
            }
        ],
    )

    def chat_simulado(instruccion, datos, *args, **kwargs):
        llamadas.append({"instruccion": instruccion, "datos": datos})
        return "No tengo evidencia del precio exacto: no verificado."

    monkeypatch.setattr(main_module, "generar", chat_simulado)

    primera = client.post(
        f"/api/chat/{reporte['id']}",
        json={"texto": "¿Cuánto cuesta el Museo Botero?"},
    )
    assert primera.status_code == 200, primera.text
    assert "no verificado" in primera.json()["respuesta"].lower()

    primer_datos = llamadas[0]["datos"]
    assert primer_datos["caso"]["id"] == reporte["id"]
    assert primer_datos["pregunta"] == "¿Cuánto cuesta el Museo Botero?"
    assert primer_datos["memoria"] == []
    assert primer_datos["fuentes"][0]["fuente"] == "guia_bogota.txt"
    assert "no verificado" in llamadas[0]["instruccion"].lower()

    segunda = client.post(
        f"/api/chat/{reporte['id']}",
        json={"texto": "¿Y qué más puedo visitar cerca?"},
    )
    assert segunda.status_code == 200, segunda.text
    segunda_datos = llamadas[1]["datos"]
    assert len(segunda_datos["memoria"]) == 2
    assert [mensaje["rol"] for mensaje in segunda_datos["memoria"]] == [
        "usuario",
        "asistente",
    ]

    historial = client.get(f"/api/chat/{reporte['id']}")
    assert historial.status_code == 200
    mensajes = historial.json()["mensajes"]
    assert len(mensajes) == 4
    assert mensajes[0]["rol"] == "usuario"
    assert mensajes[0]["texto"] == "¿Cuánto cuesta el Museo Botero?"
    assert mensajes[1]["rol"] == "asistente"
    assert "no verificado" in mensajes[1]["texto"].lower()
