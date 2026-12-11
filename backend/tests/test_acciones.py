from __future__ import annotations

import hashlib
import json

import almacen
from conftest import CONSULTA_VALIDA, crear_reporte_valido


def _hash_esperado(reporte):
    analysis = reporte["analysis"]
    contenido = {
        "reporte": reporte["id"],
        "nombre": CONSULTA_VALIDA["subject"],
        "lugares": analysis["lugares_sugeridos"],
        "tramos": analysis["tramos"],
    }
    canonico = json.dumps(
        contenido,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def test_guardado_requiere_confirmacion_explicita(client):
    reporte = crear_reporte_valido(client)

    with almacen.conectar() as conexion:
        antes = conexion.execute("SELECT COUNT(*) FROM itinerarios").fetchone()[0]

    sin_cuerpo = client.post(f"/api/itinerarios/{reporte['id']}")
    falso = client.post(
        f"/api/itinerarios/{reporte['id']}",
        json={"confirmado": False},
    )

    assert sin_cuerpo.status_code == 400
    assert falso.status_code == 400
    with almacen.conectar() as conexion:
        despues = conexion.execute("SELECT COUNT(*) FROM itinerarios").fetchone()[0]
    assert despues == antes == 0
    assert client.get("/api/itinerarios").json() == []


def test_guardado_confirmado_hash_listado_y_duplicado(client):
    reporte = crear_reporte_valido(client)

    respuesta = client.post(
        f"/api/itinerarios/{reporte['id']}",
        json={"confirmado": True},
    )
    assert respuesta.status_code == 200, respuesta.text
    guardado = respuesta.json()

    assert isinstance(guardado["id"], int)
    assert guardado["fecha"]
    assert len(guardado["hash"]) == 64
    assert guardado["hash"] == _hash_esperado(reporte)
    assert guardado["resumen_verificable"].startswith("Mapa Rolo |")
    assert guardado["lugares"] == reporte["analysis"]["lugares_sugeridos"]
    assert guardado["tramos"] == reporte["analysis"]["tramos"]
    assert guardado["traza_accion"]["accion"] == "guardar_itinerario"
    assert guardado["traza_accion"]["confirmada_por_usuario"] is True

    listado = client.get("/api/itinerarios")
    assert listado.status_code == 200
    items = listado.json()
    assert len(items) == 1
    assert items[0]["id"] == guardado["id"]
    assert items[0]["hash"] == guardado["hash"]
    assert items[0]["resumen_verificable"] == guardado["resumen_verificable"]

    detalle = client.get(f"/api/itinerarios/{guardado['id']}")
    assert detalle.status_code == 200
    assert detalle.json()["hash"] == guardado["hash"]

    historial = client.get("/api/reportes").json()
    caso = next(item for item in historial if item["id"] == reporte["id"])
    assert any(
        paso.get("accion") == "guardar_itinerario"
        for paso in caso.get("traza", [])
    )

    duplicado = client.post(
        f"/api/itinerarios/{reporte['id']}",
        json={"confirmado": True},
    )
    assert duplicado.status_code == 409
    with almacen.conectar() as conexion:
        total = conexion.execute("SELECT COUNT(*) FROM itinerarios").fetchone()[0]
    assert total == 1
