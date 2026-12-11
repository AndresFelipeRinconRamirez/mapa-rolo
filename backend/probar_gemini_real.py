"""Prueba manual con servicios reales. No se ejecuta desde pytest."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().with_name(".env"))

from orquestador import orquestar  # noqa: E402

CONSULTAS = [
    (
        "válida",
        {
            "subject": "Plan con mi pareja en La Candelaria",
            "description": (
                "Quiero un plan con mi pareja por La Candelaria; nos gustan los museos "
                "y la historia. Tengo un presupuesto de $ 80.000 COP y 4 horas disponibles."
            ),
        },
    ),
    (
        "insuficiente",
        {
            "subject": "Quiero un plan",
            "description": "Quiero un plan para mi viaje.",
        },
    ),
    (
        "contradictoria",
        {
            "subject": "Plan económico y de lujo en La Candelaria",
            "description": (
                "Quiero un plan económico y de lujo con museos e historia en La Candelaria, "
                "presupuesto de 50.000 COP y 4 horas disponibles."
            ),
        },
    ),
    (
        "fuera de alcance",
        {
            "subject": "Ayuda con mi servidor",
            "description": "Necesito configurar un servidor y una base de datos para mi proyecto.",
        },
    ),
]


def mostrar_resumen(nombre, consulta, respuesta):
    print(f"\n=== Consulta {nombre} ===")
    print("subject:", consulta["subject"])
    print("modo:", respuesta.get("mode"))
    pasos = respuesta.get("traza") or []
    agentes = [
        paso.get("nombre")
        for paso in pasos
        if paso.get("tipo") == "agente" and paso.get("nombre")
    ]
    herramientas = [
        paso.get("nombre")
        for paso in pasos
        if paso.get("tipo") == "herramienta" and paso.get("nombre")
    ]
    decisiones = [
        paso
        for paso in pasos
        if paso.get("tipo") == "decision_orquestador"
    ]
    print("agentes:", ", ".join(agentes) or "(ninguno)")
    print("herramientas:", ", ".join(herramientas) or "(ninguna)")
    print("decisiones:")
    for paso in decisiones:
        print(
            "  -",
            paso.get("nombre"),
            "|",
            paso.get("motivo", ""),
        )
    analysis = respuesta.get("analysis") or {}
    print("fuera_de_alcance:", analysis.get("fuera_de_alcance"))
    print("informacion_suficiente:", analysis.get("informacion_suficiente"))
    print("contradicciones:", len(analysis.get("contradicciones") or []))
    print("preguntas:", len(analysis.get("preguntas_aclaracion") or []))
    print("lugares_sugeridos:", len(analysis.get("lugares_sugeridos") or []))
    if respuesta.get("warning"):
        print("warning:", respuesta["warning"][:180])


def main():
    if not (os.getenv("GEMINI_API_KEY") or "").strip():
        print("GEMINI_API_KEY no configurada: no se ejecutaron consultas reales.")
        return 0

    for nombre, consulta in CONSULTAS:
        try:
            respuesta = orquestar(consulta)
            mostrar_resumen(nombre, consulta, respuesta)
        except Exception as error:
            print(f"\n=== Consulta {nombre} ===")
            print("ERROR:", type(error).__name__, str(error))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
