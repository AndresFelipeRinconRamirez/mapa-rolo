from __future__ import annotations

import main as main_module
from conftest import CONSULTA_VALIDA, crear_reporte_valido, reiniciar_aplicacion


def test_historial_sobrevive_al_reinicio_de_la_aplicacion(monkeypatch, client):
    reporte = crear_reporte_valido(client)

    monkeypatch.setattr(main_module, "recuperar", lambda texto: [])
    monkeypatch.setattr(
        main_module,
        "generar",
        lambda instruccion, datos, *args, **kwargs: "Respuesta que debe persistir.",
    )
    chat = client.post(
        f"/api/chat/{reporte['id']}",
        json={"texto": "¿Qué plan me recomiendas?"},
    )
    assert chat.status_code == 200, chat.text

    guardado = client.post(
        f"/api/itinerarios/{reporte['id']}",
        json={"confirmado": True},
    )
    assert guardado.status_code == 200, guardado.text
    itinerario = guardado.json()

    client.close()
    nueva_app = reiniciar_aplicacion()
    with nueva_app as nuevo_cliente:
        reportes = nuevo_cliente.get("/api/reportes")
        assert reportes.status_code == 200
        casos = reportes.json()
        caso = next(item for item in casos if item["id"] == reporte["id"])
        assert caso["subject"] == CONSULTA_VALIDA["subject"]
        assert caso["analysis"]["lugares_sugeridos"] == reporte["analysis"]["lugares_sugeridos"]
        assert caso["traza"]

        chat_reiniciado = nuevo_cliente.get(f"/api/chat/{reporte['id']}")
        assert chat_reiniciado.status_code == 200
        mensajes = chat_reiniciado.json()["mensajes"]
        assert len(mensajes) == 2
        assert mensajes[0]["rol"] == "usuario"
        assert mensajes[1]["rol"] == "asistente"
        assert mensajes[1]["texto"] == "Respuesta que debe persistir."

        itinerarios = nuevo_cliente.get("/api/itinerarios")
        assert itinerarios.status_code == 200
        items = itinerarios.json()
        assert len(items) == 1
        assert items[0]["id"] == itinerario["id"]
        assert items[0]["hash"] == itinerario["hash"]
        assert items[0]["lugares"] == itinerario["lugares"]
        assert items[0]["tramos"] == itinerario["tramos"]
