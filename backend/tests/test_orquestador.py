from __future__ import annotations

import agentes
import orquestador
from conftest import (
    CONSULTA_FUERA_DE_ALCANCE,
    CONSULTA_INSUFICIENTE,
    CONSULTA_VALIDA,
)
from inteligencia import ResultadoLugares


def _diagnostico(consulta):
    return agentes.analista_demo(consulta)


def test_fuera_de_alcance_detiene_el_flujo(monkeypatch):
    diagnostico = _diagnostico(CONSULTA_FUERA_DE_ALCANCE)
    diagnostico["herramientas"] = ["lugares"]
    llamadas = []

    monkeypatch.setattr(
        orquestador,
        "ejecutar_analista",
        lambda *args, **kwargs: dict(diagnostico),
    )
    monkeypatch.setattr(
        orquestador,
        "consultar_lugares",
        lambda **kwargs: llamadas.append(kwargs) or [],
    )
    monkeypatch.setattr(
        orquestador,
        "ejecutar_planificador",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("El Planificador no debe ejecutarse")
        ),
    )

    respuesta = orquestador.orquestar(CONSULTA_VALIDA)

    assert respuesta["analysis"]["fuera_de_alcance"] is True
    assert llamadas == []
    assert all(paso.get("tipo") != "herramienta" for paso in respuesta["traza"])
    assert any(
        paso.get("nombre") == "detener_por_fuera_de_alcance"
        for paso in respuesta["traza"]
    )


def test_falta_de_informacion_detiene_antes_de_planificar(monkeypatch):
    diagnostico = _diagnostico(CONSULTA_INSUFICIENTE)
    diagnostico["herramientas"] = ["lugares"]

    monkeypatch.setattr(
        orquestador,
        "ejecutar_analista",
        lambda *args, **kwargs: dict(diagnostico),
    )
    monkeypatch.setattr(
        orquestador,
        "consultar_lugares",
        lambda **kwargs: (_ for _ in ()).throw(
            AssertionError("No debe consultar lugares si falta información")
        ),
    )
    monkeypatch.setattr(
        orquestador,
        "ejecutar_planificador",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("El Planificador no debe ejecutarse")
        ),
    )

    respuesta = orquestador.orquestar(CONSULTA_VALIDA)

    assert respuesta["analysis"]["informacion_suficiente"] is False
    assert respuesta["analysis"]["preguntas_aclaracion"]
    assert respuesta["analysis"]["lugares_sugeridos"] == []
    assert respuesta["analysis"]["tramos"] == []
    assert any(
        paso.get("nombre") == "solicitar_aclaracion_sin_planificar"
        for paso in respuesta["traza"]
    )


def test_replanifica_una_sola_vez_si_lugares_devuelve_cero(monkeypatch, lugar_dataset):
    diagnostico = _diagnostico(CONSULTA_VALIDA)
    diagnostico["herramientas"] = ["lugares"]
    llamadas = []

    def lugares_con_reintento(**kwargs):
        llamadas.append(kwargs)
        if len(llamadas) == 1:
            return ResultadoLugares([], "sin coincidencias controladas")
        return ResultadoLugares([dict(lugar_dataset)])

    monkeypatch.setattr(
        orquestador,
        "ejecutar_analista",
        lambda *args, **kwargs: dict(diagnostico),
    )
    monkeypatch.setattr(orquestador, "consultar_lugares", lugares_con_reintento)

    respuesta = orquestador.orquestar(CONSULTA_VALIDA)

    assert len(llamadas) == 2
    assert any(
        paso.get("nombre") == "replanificar_lugares"
        for paso in respuesta["traza"]
    )
    assert any(
        paso.get("tipo") == "herramienta"
        and paso.get("nombre") == "lugares"
        and paso.get("intento") == 2
        for paso in respuesta["traza"]
    )
    assert respuesta["analysis"]["lugares_sugeridos"]


def test_verificador_rechaza_y_solo_hay_una_correccion(monkeypatch, lugar_dataset):
    diagnostico = _diagnostico(CONSULTA_VALIDA)
    diagnostico["herramientas"] = ["lugares"]
    llamadas_planificador = []
    llamadas_verificador = []

    def planificador_falso(
        diagnostico_actual,
        fuentes,
        datos,
        motor="gemini",
        observaciones=None,
        meta=None,
    ):
        llamadas_planificador.append(observaciones)
        return agentes.planificador_demo(
            diagnostico_actual,
            fuentes,
            datos,
            observaciones,
        )

    def verificador_falso(*args, **kwargs):
        llamadas_verificador.append(args)
        return {"aprobado": False, "observaciones": ["Rechazo controlado"]}

    monkeypatch.setattr(
        orquestador,
        "ejecutar_analista",
        lambda *args, **kwargs: dict(diagnostico),
    )
    monkeypatch.setattr(
        orquestador,
        "consultar_lugares",
        lambda **kwargs: ResultadoLugares([dict(lugar_dataset)]),
    )
    monkeypatch.setattr(orquestador, "ejecutar_planificador", planificador_falso)
    monkeypatch.setattr(orquestador, "ejecutar_verificador", verificador_falso)

    respuesta = orquestador.orquestar(CONSULTA_VALIDA)

    assert len(llamadas_planificador) == 2
    assert len(llamadas_verificador) == 2
    assert llamadas_planificador[1] == ["Rechazo controlado"]
    assert respuesta["verificacion"]["intentos"] == 2
    assert respuesta["verificacion"]["aprobado"] is False
    assert respuesta["analysis"]["advertencias_verificacion"]
    assert any(
        paso.get("nombre") == "aceptar_con_advertencias"
        for paso in respuesta["traza"]
    )
    assert sum(
        1 for paso in respuesta["traza"] if paso.get("nombre") == "Planificador"
    ) == 2
    assert sum(
        1 for paso in respuesta["traza"] if paso.get("nombre") == "Verificador"
    ) == 2


def test_verificacion_determinista_aprobada_no_llama_a_gemini(
    monkeypatch,
    lugar_dataset,
):
    diagnostico = _diagnostico(CONSULTA_VALIDA)
    diagnostico["herramientas"] = ["lugares"]
    fuentes = {"lugares": [dict(lugar_dataset)]}
    plan = agentes.planificador_demo(diagnostico, fuentes, CONSULTA_VALIDA)
    llamadas = []

    def generar_no_permitido(*args, **kwargs):
        llamadas.append((args, kwargs))
        raise AssertionError("No debe llamarse a Gemini con verificación determinista")

    monkeypatch.setattr(agentes, "generar", generar_no_permitido)
    monkeypatch.setattr(
        orquestador,
        "ejecutar_analista",
        lambda *args, **kwargs: dict(diagnostico),
    )
    monkeypatch.setattr(
        orquestador,
        "ejecutar_planificador",
        lambda *args, **kwargs: dict(plan),
    )
    monkeypatch.setattr(
        orquestador,
        "consultar_lugares",
        lambda **kwargs: ResultadoLugares([dict(lugar_dataset)]),
    )

    respuesta = orquestador._flujo(CONSULTA_VALIDA, None, "gemini")

    assert llamadas == []
    assert respuesta["verificacion"]["aprobado"] is True
    assert respuesta["verificacion"]["metodo"] == "determinista"
    assert any(
        paso.get("nombre") == "verificacion_determinista"
        for paso in respuesta["traza"]
    )
    assert not any(
        paso.get("tipo") == "llamada_gemini"
        and paso.get("nombre") == "gemini_verificador"
        for paso in respuesta["traza"]
    )
