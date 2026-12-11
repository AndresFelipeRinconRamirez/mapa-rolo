import os
import sys
import warnings

warnings.filterwarnings(
    "ignore",
    message="Using `httpx` with `starlette.testclient` is deprecated.*",
)

from fastapi.testclient import TestClient

from main import app

# La prueba debe ser reproducible y no consumir cuota de Gemini ni de ORS.
os.environ.pop("GEMINI_API_KEY", None)
os.environ.pop("ORS_API_KEY", None)

try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass


def revisar(condicion, mensaje):
    if not condicion:
        raise SystemExit(f"FALLO: {mensaje}")


def analizar(cliente, subject, description):
    respuesta = cliente.post(
        "/api/analyze",
        json={"subject": subject, "description": description},
    )
    revisar(respuesta.status_code == 200, f"HTTP {respuesta.status_code}: {respuesta.text}")
    return respuesta.json()


def nombres(traza):
    return [
        (paso.get("tipo"), paso.get("nombre"))
        for paso in traza
        if isinstance(paso, dict)
    ]


def revisar_traza(traza):
    for paso in traza:
        for campo in ("tipo", "nombre", "entrada", "resultado", "estado", "duracion_ms"):
            revisar(campo in paso, f"La traza no incluye el campo '{campo}': {paso}")
        revisar(
            isinstance(paso["duracion_ms"], (int, float)),
            f"Duración inválida en la traza: {paso}",
        )


def main():
    print("Modo de prueba: demo forzado (sin Gemini y sin ORS).")
    with TestClient(app) as cliente:
        # (a) Consulta fuera de alcance: se detiene antes de herramientas y Planificador.
        fuera = analizar(
            cliente,
            "Problema con el router",
            "Necesito ayuda para configurar la contraseña del wifi de mi servidor.",
        )
        revisar(fuera["analysis"]["fuera_de_alcance"] is True, "No se marcó fuera de alcance.")
        revisar(
            ("agente", "Planificador") not in nombres(fuera["traza"]),
            "El Planificador se ejecutó en una consulta fuera de alcance.",
        )
        revisar(
            not any(tipo == "herramienta" for tipo, _ in nombres(fuera["traza"])),
            "Se ejecutaron herramientas en una consulta fuera de alcance.",
        )
        revisar(
            any(
                paso.get("tipo") == "decision_orquestador"
                and paso.get("nombre") == "detener_por_fuera_de_alcance"
                for paso in fuera["traza"]
            ),
            "No se registró la decisión de detener por fuera de alcance.",
        )
        print(f"(a) Fuera de alcance: OK · reporte #{fuera['id']} · sin herramientas ni plan.")
        print(f"    {fuera['analysis']['recomendacion']}")

        # (b) Información insuficiente: preguntas, sin itinerario.
        insuficiente = analizar(
            cliente,
            "Plan en Bogotá",
            "Quiero hacer algo divertido en Bogotá.",
        )
        revisar(
            insuficiente["analysis"]["informacion_suficiente"] is False,
            "La consulta insuficiente se marcó como suficiente.",
        )
        revisar(
            bool(insuficiente["analysis"]["preguntas_aclaracion"]),
            "No se devolvieron preguntas de aclaración.",
        )
        revisar(
            not insuficiente["analysis"]["lugares_sugeridos"],
            "Se devolvieron lugares pese a la información insuficiente.",
        )
        revisar(
            not insuficiente["analysis"]["tramos"],
            "Se devolvieron tramos pese a la información insuficiente.",
        )
        revisar(
            ("agente", "Planificador") not in nombres(insuficiente["traza"]),
            "El Planificador se ejecutó con información insuficiente.",
        )
        print(f"(b) Información insuficiente: OK · reporte #{insuficiente['id']} · sin itinerario.")
        for pregunta in insuficiente["analysis"]["preguntas_aclaracion"]:
            print(f"    - {pregunta}")

        # (c) Consulta válida: pasan Analista, herramientas, Planificador y Verificador.
        valido = analizar(
            cliente,
            "Plan con mi pareja en La Candelaria",
            "Quiero un plan con mi pareja por La Candelaria; nos gustan los museos y la "
            "historia. Tengo un presupuesto de $ 80.000 COP y 4 horas disponibles.",
        )
        analysis = valido["analysis"]
        pasos = nombres(valido["traza"])
        revisar(analysis["fuera_de_alcance"] is False, "La consulta válida quedó fuera de alcance.")
        revisar(analysis["informacion_suficiente"] is True, "La consulta válida quedó insuficiente.")
        revisar(("agente", "Analista") in pasos, "No se registró al Analista.")
        revisar(("herramienta", "lugares") in pasos, "No se ejecutó la herramienta lugares.")
        revisar(("agente", "Planificador") in pasos, "No se registró al Planificador.")
        revisar(("agente", "Verificador") in pasos, "No se registró al Verificador.")
        revisar(len(analysis["lugares_sugeridos"]) >= 2, "El plan no tiene al menos dos lugares.")
        revisar(len(analysis["tramos"]) >= 1, "El plan no tiene tramos.")
        revisar(valido["verificacion"]["aprobado"] is True, "El Verificador no aprobó el plan válido.")
        revisar_traza(valido["traza"])
        print(
            f"(c) Consulta válida: OK · reporte #{valido['id']} · "
            f"{len(analysis['lugares_sugeridos'])} lugares · {len(analysis['tramos'])} tramo(s) · "
            f"verificación aprobada en {valido['verificacion']['intentos']} intento(s)."
        )
        for paso in valido["traza"]:
            if paso.get("tipo") == "decision_orquestador":
                print(f"    Decisión: {paso.get('nombre')} · {paso.get('motivo', '')}")
        for lugar in analysis["lugares_sugeridos"]:
            print(f"    - {lugar['nombre']} · fuente: {lugar['fuente']}")

        # (d) Guardar sin confirmación: HTTP 400 y sin registro nuevo.
        antes = cliente.get("/api/itinerarios").json()
        sin_confirmar = cliente.post(f"/api/itinerarios/{valido['id']}", json={})
        revisar(
            sin_confirmar.status_code == 400,
            f"Se esperaba HTTP 400 sin confirmación y se obtuvo {sin_confirmar.status_code}.",
        )
        sin_cuerpo = cliente.post(f"/api/itinerarios/{valido['id']}")
        revisar(
            sin_cuerpo.status_code == 400,
            f"Se esperaba HTTP 400 sin cuerpo y se obtuvo {sin_cuerpo.status_code}.",
        )
        falso = cliente.post(
            f"/api/itinerarios/{valido['id']}",
            json={"confirmado": False},
        )
        revisar(falso.status_code == 400, "El valor confirmado=false no produjo HTTP 400.")
        despues = cliente.get("/api/itinerarios").json()
        revisar(
            len(despues) == len(antes),
            "Se creó un itinerario aunque faltaba la confirmación.",
        )
        revisar(
            not any(item.get("reporte") == valido["id"] for item in despues),
            "El reporte quedó guardado pese a rechazar la confirmación.",
        )
        print(f"(d) Guardado sin confirmación: OK · HTTP 400 · {sin_confirmar.json()['detail']}")

        # (e) Guardar con confirmación: queda el itinerario y se puede consultar.
        confirmado = cliente.post(
            f"/api/itinerarios/{valido['id']}",
            json={"confirmado": True},
        )
        revisar(
            confirmado.status_code == 200,
            f"El guardado confirmado falló: HTTP {confirmado.status_code}: {confirmado.text}",
        )
        guardado = confirmado.json()
        for campo in ("id", "fecha", "lugares", "tramos", "hash", "resumen_verificable"):
            revisar(campo in guardado, f"El itinerario guardado no incluye '{campo}'.")
        revisar(len(guardado["hash"]) == 64, "El hash verificable no tiene 64 caracteres.")
        revisar(
            len(guardado["lugares"]) == len(analysis["lugares_sugeridos"]),
            "Los lugares guardados no coinciden con el plan.",
        )
        revisar(
            len(guardado["tramos"]) == len(analysis["tramos"]),
            "Los tramos guardados no coinciden con el plan.",
        )
        detalle = cliente.get(f"/api/itinerarios/{guardado['id']}")
        revisar(detalle.status_code == 200, "GET /api/itinerarios/{id} no devolvió el itinerario.")
        revisar(detalle.json()["hash"] == guardado["hash"], "El detalle devolvió otro hash.")
        listado = cliente.get("/api/itinerarios").json()
        revisar(
            any(item.get("id") == guardado["id"] for item in listado),
            "GET /api/itinerarios no incluye el itinerario guardado.",
        )
        revisar(
            any(
                item.get("reporte") == valido["id"] and item.get("id") == guardado["id"]
                for item in listado
            ),
            "El listado no relaciona el itinerario con su reporte.",
        )
        reporte_actualizado = next(
            item for item in cliente.get("/api/reportes").json() if item["id"] == valido["id"]
        )
        accion = next(
            (
                paso
                for paso in reporte_actualizado.get("traza", [])
                if paso.get("tipo") == "accion"
                and paso.get("nombre") == "guardar_itinerario"
            ),
            None,
        )
        revisar(accion is not None, "La acción guardar_itinerario no quedó en la traza del reporte.")
        revisar(accion.get("confirmada_por_usuario") is True, "La acción no registra la confirmación.")
        revisar(
            accion.get("resultado", {}).get("id") == guardado["id"],
            "La acción no registra el id del itinerario guardado.",
        )
        print(
            f"(e) Guardado confirmado: OK · itinerario #{guardado['id']} · "
            f"fecha {guardado['fecha']} · {guardado['resumen_verificable']}"
        )
        print(f"    Hash: {guardado['hash']}")

        # (f) Segundo guardado: 409 y sin duplicados.
        antes_segundo = len(cliente.get("/api/itinerarios").json())
        duplicado = cliente.post(
            f"/api/itinerarios/{valido['id']}",
            json={"confirmado": True},
        )
        revisar(
            duplicado.status_code == 409,
            f"El segundo guardado debía ser HTTP 409 y fue {duplicado.status_code}.",
        )
        despues_segundo = len(cliente.get("/api/itinerarios").json())
        revisar(
            despues_segundo == antes_segundo,
            "El segundo guardado creó un itinerario duplicado.",
        )
        print(f"(f) Segundo guardado: OK · HTTP 409 · sin duplicados · {duplicado.json()['detail']}")

    print("\nOK: las seis verificaciones del orquestador y del guardado pasaron.")


if __name__ == "__main__":
    main()
