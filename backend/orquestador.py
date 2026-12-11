from __future__ import annotations

import os
import time

from agentes import (
    DEFINICION_AGENTES,
    ejecutar_analista,
    ejecutar_planificador,
    ejecutar_verificador,
    filtrar_plan_evidencia,
    preparar_plan,
)
from esquemas import AnalisisTuristico
from inteligencia import (
    clima_bogota,
    consultar_lugares,
    geocodificar_lugar,
    ideal_para_desde_texto,
    nivel_costo_para_presupuesto,
    recuperar,
    ubicacion,
)

MENSAJE_FUERA_DE_ALCANCE = (
    "Mapa Rolo solo atiende turismo y planificación de experiencias en Bogotá, Colombia. "
    "No ejecuté herramientas ni armé un itinerario porque la consulta está fuera de alcance. "
    "Reformula tu solicitud con intereses, presupuesto, tiempo y zona de Bogotá."
)
MENSAJE_DEMO = (
    "Modo demostración: no se ejecutó Gemini. Los lugares provienen del dataset propio y "
    "deben verificarse en canales oficiales. Los tramos usan OpenRouteService o una "
    "estimación en línea recta si el servicio no está disponible."
)


def _recortar(valor, limite=240):
    texto = str(valor or "")
    if len(texto) <= limite:
        return texto
    return texto[: limite - 1].rstrip() + "…"


def _paso(tipo, nombre, entrada=None, resultado=None, estado="ok", duracion_ms=0, motivo="", **extra):
    paso = {
        "tipo": tipo,
        "nombre": nombre,
        "entrada": entrada if entrada is not None else {},
        "resultado": resultado,
        "estado": estado,
        "duracion_ms": max(0, int(round(duracion_ms or 0))),
    }
    if motivo:
        paso["motivo"] = str(motivo)
    paso.update(extra)
    return paso


def _decision(nombre, entrada, resultado, motivo, estado="ok"):
    return _paso(
        "decision_orquestador",
        nombre,
        entrada,
        resultado,
        estado=estado,
        motivo=motivo,
    )


def _zona_origen(diagnostico, datos):
    if diagnostico.get("zona_preferida"):
        return "usuario"
    if datos.get("lat") is not None and datos.get("lon") is not None:
        return "ubicacion"
    return "no_indicada"


def _parametros_lugares(diagnostico, datos):
    return {
        "intereses": diagnostico.get("intereses") or [],
        "localidad": diagnostico.get("zona_preferida"),
        "nivel_costo_max": nivel_costo_para_presupuesto(
            diagnostico.get("presupuesto_cop"), datos.get("description", "")
        ),
        "duracion_max_horas": diagnostico.get("tiempo_disponible_horas"),
        "ideal_para": ideal_para_desde_texto(datos.get("description", "")),
        "limite": 6,
    }


def _estado_resultado(valor):
    if isinstance(valor, dict) and valor.get("estado") in ("ok", "estimado", "error"):
        return valor["estado"], valor.get("motivo", "")
    return "ok", ""


def _ejecutar(funcion, *args, **kwargs):
    inicio = time.perf_counter()
    try:
        valor = funcion(*args, **kwargs)
        estado, motivo = _estado_resultado(valor)
    except Exception as error:
        valor = None
        estado = "error"
        motivo = f"{type(error).__name__}: {error}"
    duracion_ms = int(round((time.perf_counter() - inicio) * 1000))
    return valor, estado, motivo, duracion_ms


def _resumen_diagnostico(diagnostico):
    claves = (
        "tipo_consulta",
        "intereses",
        "presupuesto_cop",
        "tiempo_disponible_horas",
        "zona_preferida",
        "zona_origen",
        "informacion_suficiente",
        "preguntas_aclaracion",
        "contradicciones",
        "fuera_de_alcance",
        "herramientas",
    )
    return {clave: diagnostico.get(clave) for clave in claves}


def _resumen_lugares(valor):
    if not isinstance(valor, list):
        return {"resultados": 0}
    nombres = [
        {
            "nombre": lugar.get("nombre"),
            "nivel_costo": lugar.get("nivel_costo"),
        }
        for lugar in valor[:8]
        if isinstance(lugar, dict)
    ]
    resumen = {"resultados": len(valor), "lugares": nombres}
    if len(valor) > len(nombres):
        resumen["omitidos"] = len(valor) - len(nombres)
    motivo = getattr(valor, "motivo", "")
    if motivo:
        resumen["motivo"] = motivo
    return resumen


def _resumen_herramienta(nombre, valor):
    if nombre == "lugares":
        return _resumen_lugares(valor)
    if nombre == "rag":
        if not isinstance(valor, list):
            return {"fragmentos": 0}
        fuentes = []
        for fragmento in valor:
            if isinstance(fragmento, dict) and fragmento.get("fuente") not in fuentes:
                fuentes.append(fragmento.get("fuente"))
        return {"fragmentos": len(valor), "fuentes": fuentes}
    if isinstance(valor, dict):
        return valor
    if isinstance(valor, list):
        return {"resultados": len(valor)}
    return valor


def _resumen_plan(plan):
    lugares = [
        lugar.get("nombre")
        for lugar in (plan.get("lugares_sugeridos") or [])
        if isinstance(lugar, dict)
    ]
    tramos = plan.get("tramos") or []
    return {
        "recomendacion": _recortar(plan.get("recomendacion"), 320),
        "lugares": lugares,
        "tramos": len(tramos),
        "estados_tramos": sorted({tramo.get("estado") for tramo in tramos if tramo.get("estado")}),
    }


def _resumen_verificacion(verificacion):
    return {
        "aprobado": verificacion.get("aprobado"),
        "metodo": verificacion.get("metodo", "determinista"),
        "observaciones": verificacion.get("observaciones") or [],
    }


def _paso_gemini(nombre, meta, **extra):
    if not meta:
        return None
    return _paso(
        "llamada_gemini",
        nombre,
        {
            "modelo": meta.get("modelo"),
            "max_output_tokens": meta.get("max_output_tokens"),
            "thinking_budget": meta.get("thinking_budget"),
            "timeout_ms": meta.get("timeout_ms"),
            "intentos": meta.get("intentos"),
        },
        {
            "tokens_entrada": meta.get("tokens_entrada"),
            "tokens_salida": meta.get("tokens_salida"),
            "tokens_pensamiento": meta.get("tokens_pensamiento"),
        },
        estado=meta.get("estado", "ok"),
        duracion_ms=meta.get("duracion_ms", 0),
        motivo=meta.get("motivo", ""),
        reintentos=meta.get("reintentos", 0),
        **extra,
    )


def _agregar_trazas_ruta(traza, trazas_ruta, intento=1):
    for paso in trazas_ruta:
        traza.append(
            _paso(
                "herramienta",
                "ruta",
                {
                    "parametros": paso.get("parametros") or {},
                    "intento": intento,
                },
                paso.get("resultado"),
                estado=paso.get("estado", "ok"),
                duracion_ms=paso.get("duracion_ms", 0),
                motivo=paso.get("motivo", ""),
            )
        )


def _construir_analisis(
    diagnostico,
    recomendacion,
    lugares_sugeridos=None,
    tramos=None,
    advertencias=None,
):
    campos = {
        clave: valor
        for clave, valor in diagnostico.items()
        if clave not in ("herramientas", "consulta_geocodificacion")
    }
    return AnalisisTuristico(
        **campos,
        recomendacion=recomendacion,
        lugares_sugeridos=lugares_sugeridos or [],
        tramos=tramos or [],
        advertencias_verificacion=advertencias or [],
    )


def _respuesta(analisis, motor, traza, fuentes, verificacion):
    respuesta = {
        "analysis": analisis.model_dump(),
        "mode": motor,
        "traza": traza,
        "fuentes": fuentes,
        "verificacion": verificacion,
    }
    if motor == "demo":
        respuesta["warning"] = MENSAJE_DEMO
    return respuesta


def _decision_motor(motor, motivo):
    return _decision(
        "seleccionar_motor",
        {"motor": motor},
        f"Se ejecutará el flujo en modo {motor}.",
        motivo,
    )


def _flujo(consulta, imagen, motor):
    traza: list[dict] = []
    fuentes: dict = {}

    # 1. Agente Analista.
    meta_analista = {}
    inicio = time.perf_counter()
    opciones_meta = {"meta": meta_analista} if motor == "gemini" else {}
    diagnostico = ejecutar_analista(consulta, imagen, motor, **opciones_meta)
    duracion_ms = int(round((time.perf_counter() - inicio) * 1000))
    diagnostico["zona_origen"] = _zona_origen(diagnostico, consulta)
    traza.append(
        _paso(
            "agente",
            "Analista",
            {
                "subject": consulta.get("subject"),
                "descripcion": _recortar(consulta.get("description"), 220),
                "coordenadas": consulta.get("lat") is not None and consulta.get("lon") is not None,
                "imagen": bool(imagen),
                "motor": motor,
            },
            _resumen_diagnostico(diagnostico),
            duracion_ms=duracion_ms,
        )
    )
    if meta_analista:
        traza.append(_paso_gemini("gemini_analista", meta_analista))

    # Decisión (a): fuera de alcance detiene todo.
    if diagnostico.get("fuera_de_alcance"):
        traza.append(
            _decision(
                "detener_por_fuera_de_alcance",
                {"fuera_de_alcance": True},
                "Flujo detenido: no se ejecutan herramientas ni Planificador.",
                "El Analista marcó la consulta fuera del dominio de turismo en Bogotá.",
            )
        )
        analisis = _construir_analisis(
            diagnostico,
            MENSAJE_FUERA_DE_ALCANCE,
            advertencias=[],
        )
        return _respuesta(
            analisis,
            motor,
            traza,
            fuentes,
            {
                "aprobado": False,
                "intentos": 0,
                "observaciones": ["No se generó un plan porque la consulta está fuera de alcance."],
            },
        )

    # Decisión (b): contradicciones o falta de datos detienen la planificación.
    if diagnostico.get("contradicciones") or not diagnostico.get("informacion_suficiente"):
        preguntas = diagnostico.get("preguntas_aclaracion") or []
        if diagnostico.get("contradicciones") and not preguntas:
            preguntas = [
                "¿Qué preferencia quieres priorizar para resolver la contradicción detectada?"
            ]
        motivo = "Faltan datos para planificar." if not diagnostico.get("informacion_suficiente") else (
            "El Analista detectó contradicciones."
        )
        traza.append(
            _decision(
                "solicitar_aclaracion_sin_planificar",
                {
                    "informacion_suficiente": diagnostico.get("informacion_suficiente"),
                    "contradicciones": diagnostico.get("contradicciones") or [],
                    "preguntas": preguntas,
                },
                "Flujo detenido antes del Planificador; se devuelven preguntas de aclaración.",
                motivo,
            )
        )
        recomendacion = (
            "Para armar un itinerario necesito que aclares lo siguiente: "
            + " ".join(preguntas)
        )
        if diagnostico.get("contradicciones"):
            recomendacion += " " + " ".join(diagnostico["contradicciones"])
        diagnostico["preguntas_aclaracion"] = preguntas
        analisis = _construir_analisis(
            diagnostico,
            recomendacion,
            advertencias=[],
        )
        return _respuesta(
            analisis,
            motor,
            traza,
            fuentes,
            {
                "aprobado": False,
                "intentos": 0,
                "observaciones": ["No se generó itinerario porque faltan datos o hay contradicciones."],
            },
        )

    # Decisión (c): preparar herramientas elegidas por el Analista.
    herramientas = list(dict.fromkeys(diagnostico.get("herramientas") or []))
    if not {"lugares", "rag"} & set(herramientas):
        herramientas.insert(0, "lugares")
        traza.append(
            _decision(
                "agregar_herramienta_de_evidencia",
                {"herramientas_analista": diagnostico.get("herramientas") or []},
                {"herramientas": herramientas},
                "El Analista no eligió una fuente de lugares; se consulta el dataset propio para evitar un plan sin evidencia.",
            )
        )

    lugares_params = None
    for nombre in dict.fromkeys(herramientas):
        if nombre == "ruta":
            # Los tramos se calculan después de que el Planificador elija las paradas.
            continue

        if nombre == "lugares":
            parametros = _parametros_lugares(diagnostico, consulta)
            lugares_params = parametros
            valor, estado, motivo, duracion_ms = _ejecutar(consultar_lugares, **parametros)
            if valor is None:
                valor = []
            if not valor:
                motivo = getattr(valor, "motivo", "") or motivo
            fuentes["lugares"] = list(valor)
            if not valor:
                fuentes["lugares_motivo"] = motivo
            else:
                fuentes.pop("lugares_motivo", None)
            traza.append(
                _paso(
                    "herramienta",
                    "lugares",
                    {"parametros": parametros},
                    _resumen_herramienta("lugares", valor),
                    estado=estado,
                    duracion_ms=duracion_ms,
                    motivo=motivo if not valor else "",
                    intento=1,
                )
            )

            # Decisión (c): replanificación única si el dataset no devuelve resultados.
            if not valor:
                relajados = dict(parametros)
                cambios = []
                if relajados.get("nivel_costo_max"):
                    relajados["nivel_costo_max"] = None
                    cambios.append("quitar nivel_costo_max")
                if relajados.get("ideal_para"):
                    relajados["ideal_para"] = None
                    cambios.append("quitar ideal_para")
                motivo_replan = (
                    "La herramienta lugares devolvió 0 resultados; se relajan filtros una sola vez."
                )
                if not cambios:
                    motivo_replan += " No había nivel_costo_max ni ideal_para por relajar; se reintenta sin cambios."
                traza.append(
                    _decision(
                        "replanificar_lugares",
                        {
                            "parametros_originales": parametros,
                            "parametros_relajados": relajados,
                            "cambios": cambios,
                        },
                        "Se ejecutará un único reintento de la herramienta lugares.",
                        motivo_replan,
                    )
                )
                valor, estado, motivo, duracion_ms = _ejecutar(
                    consultar_lugares, **relajados
                )
                if valor is None:
                    valor = []
                if not valor:
                    motivo = getattr(valor, "motivo", "") or motivo
                fuentes["lugares"] = list(valor)
                if not valor:
                    fuentes["lugares_motivo"] = motivo
                else:
                    fuentes.pop("lugares_motivo", None)
                traza.append(
                    _paso(
                        "herramienta",
                        "lugares",
                        {"parametros": relajados, "intento": 2},
                        _resumen_herramienta("lugares", valor),
                        estado=estado,
                        duracion_ms=duracion_ms,
                        motivo=motivo if not valor else "",
                        intento=2,
                    )
                )
        elif nombre == "rag":
            parametros = {
                "consulta": f"{consulta.get('subject', '')} {consulta.get('description', '')}"
            }
            valor, estado, motivo, duracion_ms = _ejecutar(
                recuperar, parametros["consulta"]
            )
            fuentes["rag"] = valor or []
            traza.append(
                _paso(
                    "herramienta",
                    "rag",
                    {"parametros": {"consulta": _recortar(parametros["consulta"], 180)}},
                    _resumen_herramienta("rag", valor),
                    estado=estado,
                    duracion_ms=duracion_ms,
                    motivo=motivo,
                )
            )
        elif nombre == "clima":
            valor, estado, motivo, duracion_ms = _ejecutar(clima_bogota)
            fuentes["clima"] = valor
            traza.append(
                _paso(
                    "herramienta",
                    "clima",
                    {"parametros": {"ciudad": "Bogotá"}},
                    _resumen_herramienta("clima", valor),
                    estado=estado,
                    duracion_ms=duracion_ms,
                    motivo=motivo,
                )
            )
        elif nombre == "ubicacion":
            if consulta.get("lat") is None or consulta.get("lon") is None:
                valor = {
                    "estado": "error",
                    "motivo": "Coordenadas no disponibles.",
                    "fuente": "OpenStreetMap/Nominatim",
                }
                estado, motivo, duracion_ms = "error", "Coordenadas no disponibles.", 0
            else:
                valor, estado, motivo, duracion_ms = _ejecutar(
                    ubicacion, consulta["lat"], consulta["lon"]
                )
            fuentes["ubicacion"] = valor
            traza.append(
                _paso(
                    "herramienta",
                    "ubicacion",
                    {
                        "parametros": {
                            "lat": consulta.get("lat"),
                            "lon": consulta.get("lon"),
                        }
                    },
                    _resumen_herramienta("ubicacion", valor),
                    estado=estado,
                    duracion_ms=duracion_ms,
                    motivo=motivo,
                )
            )
        elif nombre == "geocodificar":
            texto = (
                diagnostico.get("consulta_geocodificacion")
                or diagnostico.get("zona_preferida")
                or consulta.get("subject")
                or ""
            ).strip()
            if texto:
                valor, estado, motivo, duracion_ms = _ejecutar(
                    geocodificar_lugar, texto
                )
            else:
                valor = {
                    "estado": "error",
                    "motivo": "No hay zona o dirección para geocodificar.",
                    "fuente": "OpenStreetMap/Nominatim",
                }
                estado, motivo, duracion_ms = (
                    "error",
                    "No hay zona o dirección para geocodificar.",
                    0,
                )
            fuentes["geocodificar"] = valor
            traza.append(
                _paso(
                    "herramienta",
                    "geocodificar",
                    {"parametros": {"texto": texto}},
                    _resumen_herramienta("geocodificar", valor),
                    estado=estado,
                    duracion_ms=duracion_ms,
                    motivo=motivo,
                )
            )

    # 2. Agente Planificador.
    meta_planificador = {}
    inicio = time.perf_counter()
    opciones_meta = {"meta": meta_planificador} if motor == "gemini" else {}
    propuesta = ejecutar_planificador(
        diagnostico,
        fuentes,
        consulta,
        motor,
        **opciones_meta,
    )
    plan, trazas_ruta, _ = preparar_plan(
        propuesta,
        diagnostico,
        fuentes,
        consulta,
        ajustar_tiempo=True,
    )
    duracion_plan = int(round((time.perf_counter() - inicio) * 1000))
    traza.append(
        _paso(
            "agente",
            "Planificador",
            {
                "herramientas": [nombre for nombre in fuentes if nombre != "lugares_motivo"],
                "intento": 1,
            },
            _resumen_plan(plan),
            duracion_ms=duracion_plan,
            intento=1,
        )
    )
    if meta_planificador:
        traza.append(_paso_gemini("gemini_planificador", meta_planificador, intento=1))
    _agregar_trazas_ruta(traza, trazas_ruta, intento=1)

    if not plan.get("tramos") and (
        "ruta" in herramientas or len(plan.get("lugares_sugeridos") or []) >= 2
    ):
        traza.append(
            _paso(
                "herramienta",
                "ruta",
                {"parametros": {"perfil": "calculado por el sistema"}, "intento": 1},
                [],
                estado="error",
                duracion_ms=0,
                motivo="No hay al menos dos lugares con coordenadas para calcular tramos.",
            )
        )

    # 3. Agente Verificador y una única corrección.
    meta_verificador = {}
    inicio = time.perf_counter()
    opciones_meta = {"meta": meta_verificador} if motor == "gemini" else {}
    verificacion = ejecutar_verificador(
        diagnostico,
        plan,
        fuentes,
        consulta,
        motor,
        **opciones_meta,
    )
    duracion_verificacion = int(round((time.perf_counter() - inicio) * 1000))
    traza.append(
        _paso(
            "agente",
            "Verificador",
            {
                "lugares": len(plan.get("lugares_sugeridos") or []),
                "tramos": len(plan.get("tramos") or []),
                "intento": 1,
            },
            _resumen_verificacion(verificacion),
            duracion_ms=duracion_verificacion,
            intento=1,
        )
    )
    if verificacion.get("metodo") == "determinista":
        traza.append(
            _decision(
                "verificacion_determinista",
                {"aprobado": verificacion.get("aprobado")},
                "Verificación completada sin llamada al modelo.",
                "Los chequeos deterministas pasaron sin advertencias.",
            )
        )
    elif meta_verificador:
        traza.append(_paso_gemini("gemini_verificador", meta_verificador, intento=1))
        traza.append(
            _decision(
                "verificador_llm_consultado",
                {"chequeos": verificacion.get("observaciones") or []},
                "El Verificador LLM revisó el resumen compacto.",
                "Los chequeos deterministas detectaron ambigüedad o advertencias.",
            )
        )
    intentos = 1
    advertencias: list[str] = []

    if verificacion.get("aprobado"):
        traza.append(
            _decision(
                "aprobado_por_verificador",
                {"intento": 1},
                "El plan se devuelve sin correcciones.",
                "El Verificador aprobó el plan en el primer intento.",
            )
        )
    else:
        traza.append(
            _decision(
                "reenviar_planificador",
                {"observaciones": verificacion.get("observaciones") or []},
                "El Planificador recibirá las observaciones para una única corrección.",
                "El Verificador rechazó el plan inicial.",
                estado="error",
            )
        )

        meta_planificador = {}
        inicio = time.perf_counter()
        opciones_meta = {"meta": meta_planificador} if motor == "gemini" else {}
        propuesta = ejecutar_planificador(
            diagnostico,
            fuentes,
            consulta,
            motor,
            observaciones=verificacion.get("observaciones") or [],
            **opciones_meta,
        )
        plan, trazas_ruta, _ = preparar_plan(
            propuesta,
            diagnostico,
            fuentes,
            consulta,
            ajustar_tiempo=True,
        )
        duracion_plan = int(round((time.perf_counter() - inicio) * 1000))
        traza.append(
            _paso(
                "agente",
                "Planificador",
                {
                    "herramientas": [nombre for nombre in fuentes if nombre != "lugares_motivo"],
                    "observaciones": verificacion.get("observaciones") or [],
                    "intento": 2,
                },
                _resumen_plan(plan),
                duracion_ms=duracion_plan,
                intento=2,
            )
        )
        if meta_planificador:
            traza.append(
                _paso_gemini("gemini_planificador", meta_planificador, intento=2)
            )
        _agregar_trazas_ruta(traza, trazas_ruta, intento=2)

        meta_verificador = {}
        inicio = time.perf_counter()
        opciones_meta = {"meta": meta_verificador} if motor == "gemini" else {}
        verificacion = ejecutar_verificador(
            diagnostico,
            plan,
            fuentes,
            consulta,
            motor,
            **opciones_meta,
        )
        duracion_verificacion = int(round((time.perf_counter() - inicio) * 1000))
        traza.append(
            _paso(
                "agente",
                "Verificador",
                {
                    "lugares": len(plan.get("lugares_sugeridos") or []),
                    "tramos": len(plan.get("tramos") or []),
                    "intento": 2,
                },
                _resumen_verificacion(verificacion),
                duracion_ms=duracion_verificacion,
                intento=2,
            )
        )
        if verificacion.get("metodo") == "determinista":
            traza.append(
                _decision(
                    "verificacion_determinista",
                    {"aprobado": verificacion.get("aprobado"), "intento": 2},
                    "Verificación completada sin llamada al modelo.",
                    "Los chequeos deterministas pasaron sin advertencias.",
                )
            )
        elif meta_verificador:
            traza.append(
                _paso_gemini("gemini_verificador", meta_verificador, intento=2)
            )
            traza.append(
                _decision(
                    "verificador_llm_consultado",
                    {"chequeos": verificacion.get("observaciones") or [], "intento": 2},
                    "El Verificador LLM revisó el resumen compacto.",
                    "Los chequeos deterministas detectaron ambigüedad o advertencias.",
                )
            )
        intentos = 2

        if verificacion.get("aprobado"):
            traza.append(
                _decision(
                    "aprobado_tras_correccion",
                    {"intento": 2},
                    "El plan corregido se devuelve aprobado.",
                    "El Verificador aprobó el plan después de la única corrección.",
                )
            )
        else:
            traza.append(
                _decision(
                    "aceptar_con_advertencias",
                    {"observaciones": verificacion.get("observaciones") or []},
                    "El plan se devuelve marcado con advertencias, sin otro ciclo.",
                    "El Verificador rechazó el plan por segunda vez; no se entra en bucle.",
                    estado="error",
                )
            )
            advertencias = list(verificacion.get("observaciones") or [])

            # Seguridad adicional: nunca devolver lugares inventados como parte del plan.
            limpio, descartados = filtrar_plan_evidencia(plan, fuentes)
            if descartados:
                traza.append(
                    _decision(
                        "retirar_lugares_sin_evidencia",
                        {"lugares_descartados": descartados},
                        "Se retiraron los lugares que no aparecen en las fuentes.",
                        "El plan seguía conteniendo lugares fuera de la evidencia después del reintento.",
                        estado="error",
                    )
                )
                advertencias.append(
                    "Se retiraron lugares sin evidencia: " + ", ".join(descartados) + "."
                )
                plan = limpio

    fuentes["ruta"] = plan.get("tramos") or []
    analisis = _construir_analisis(
        diagnostico,
        plan.get("recomendacion") or "",
        lugares_sugeridos=plan.get("lugares_sugeridos") or [],
        tramos=plan.get("tramos") or [],
        advertencias=advertencias,
    )
    return _respuesta(
        analisis,
        motor,
        traza,
        fuentes,
        {
            "aprobado": bool(verificacion.get("aprobado")),
            "metodo": verificacion.get("metodo", "determinista"),
            "intentos": intentos,
            "observaciones": verificacion.get("observaciones") or [],
        },
    )


def orquestar(consulta, imagen=None):
    """Coordina Analista, herramientas, Planificador y Verificador."""

    if os.getenv("GEMINI_API_KEY"):
        try:
            respuesta = _flujo(consulta, imagen, "gemini")
            respuesta["traza"].insert(
                0,
                _decision_motor("gemini", "GEMINI_API_KEY está configurada."),
            )
            return respuesta
        except Exception as error:
            motivo = getattr(error, "motivo", None) or (
                f"Fallo de Gemini: {type(error).__name__}: {_recortar(error, 180)}"
            )
            meta_error = getattr(error, "meta", None) or {}
            respuesta = _flujo(consulta, imagen, "demo")
            respuesta["mode"] = "demo"
            respuesta["warning"] = (
                f"{motivo}. Se usó el modo demo; verifica los datos en fuentes oficiales."
            )
            entrada = {"motor_intentado": "gemini"}
            if meta_error:
                entrada["error_gemini"] = {
                    clave: meta_error.get(clave)
                    for clave in (
                        "modelo",
                        "duracion_ms",
                        "tokens_entrada",
                        "tokens_salida",
                        "reintentos",
                    )
                }
            respuesta["traza"].insert(
                0,
                _decision(
                    "fallback_modo_demo",
                    entrada,
                    "Se ejecutó el flujo demo completo.",
                    motivo,
                    estado="error",
                ),
            )
            return respuesta

    respuesta = _flujo(consulta, imagen, "demo")
    respuesta["traza"].insert(
        0,
        _decision_motor("demo", "No hay GEMINI_API_KEY; se usa el modo demo existente."),
    )
    return respuesta


__all__ = ["DEFINICION_AGENTES", "orquestar"]
