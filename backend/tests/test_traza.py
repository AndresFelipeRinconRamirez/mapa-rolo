from __future__ import annotations

import json

from conftest import (
    CONSULTA_FUERA_DE_ALCANCE,
    CONSULTA_VALIDA,
)


def _claves_recursivas(valor):
    if isinstance(valor, dict):
        for clave, contenido in valor.items():
            yield clave
            yield from _claves_recursivas(contenido)
    elif isinstance(valor, list):
        for contenido in valor:
            yield from _claves_recursivas(contenido)


def test_traza_persistida_de_cada_procesamiento(client):
    valido = client.post("/api/analyze", json=CONSULTA_VALIDA)
    fuera = client.post("/api/analyze", json=CONSULTA_FUERA_DE_ALCANCE)
    assert valido.status_code == 200
    assert fuera.status_code == 200

    casos = client.get("/api/reportes").json()
    por_id = {caso["id"]: caso for caso in casos}
    caso_valido = por_id[valido.json()["id"]]
    caso_fuera = por_id[fuera.json()["id"]]

    assert caso_valido["traza"]
    assert caso_fuera["traza"]
    assert caso_valido["fuentes"]["lugares"]

    tipos = {paso["tipo"] for paso in caso_valido["traza"]}
    assert {"agente", "herramienta", "decision_orquestador"} <= tipos
    nombres_agentes = {
        paso["nombre"]
        for paso in caso_valido["traza"]
        if paso["tipo"] == "agente"
    }
    assert {"Analista", "Planificador", "Verificador"} <= nombres_agentes
    herramientas = {
        paso["nombre"]
        for paso in caso_valido["traza"]
        if paso["tipo"] == "herramienta"
    }
    assert {"lugares", "ruta"} <= herramientas
    assert "clima" not in herramientas

    for paso in caso_valido["traza"]:
        assert paso["estado"] in {"ok", "estimado", "error"}
        assert isinstance(paso["duracion_ms"], int)
        assert paso["duracion_ms"] >= 0
        assert set(paso) >= {"tipo", "nombre", "entrada", "resultado", "estado"}

    # La traza guarda decisiones y evidencias, no cadenas de razonamiento interno.
    prohibidas = {"razonamiento", "chain_of_thought", "thinking", "scratchpad"}
    assert not (set(_claves_recursivas(caso_valido["traza"])) & prohibidas)
    texto = json.dumps(caso_valido["traza"], ensure_ascii=False).lower()
    assert "razonamiento interno" not in texto

    assert all(
        paso["tipo"] != "herramienta" for paso in caso_fuera["traza"]
    )
    assert any(
        paso["nombre"] == "detener_por_fuera_de_alcance"
        for paso in caso_fuera["traza"]
    )
