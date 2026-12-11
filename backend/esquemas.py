from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ConsultaTuristica(BaseModel):
    """Datos mínimos que envía la persona desde el formulario."""

    subject: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=8, max_length=3000)


class LugarSugerido(BaseModel):
    nombre: str
    tipo: str
    motivo: str
    fuente: str


class Tramo(BaseModel):
    desde: str
    hasta: str
    distancia_km: float | None = None
    duracion_min: float | None = None
    perfil: Literal["foot-walking", "driving-car", "cycling-regular"]
    estado: Literal["ok", "estimado", "error"]
    fuente: str


class DiagnosticoTuristico(BaseModel):
    """Salida del agente Analista. No incluye la recomendación final."""

    tipo_consulta: Literal["lugar", "actividad", "itinerario", "otro"]
    intereses: list[str]
    presupuesto_cop: int | None = None
    tiempo_disponible_horas: float | None = None
    zona_preferida: str | None = None
    consulta_geocodificacion: str | None = None
    zona_origen: Literal["usuario", "ubicacion", "no_indicada"] = "no_indicada"
    informacion_suficiente: bool
    preguntas_aclaracion: list[str]
    contradicciones: list[str]
    fuera_de_alcance: bool
    resumen: str
    herramientas: list[
        Literal["lugares", "rag", "clima", "ubicacion", "geocodificar", "ruta"]
    ] = Field(default_factory=list)


class ResolucionTuristica(BaseModel):
    """Salida del agente Planificador. Los tramos los completa el sistema."""

    recomendacion: str
    lugares_sugeridos: list[LugarSugerido] = Field(default_factory=list)
    tramos: list[Tramo] = Field(default_factory=list)


class VerificacionTuristica(BaseModel):
    """Salida del agente Verificador."""

    aprobado: bool
    observaciones: list[str] = Field(default_factory=list)


class AnalisisTuristico(BaseModel):
    """Esquema final y único que consume el frontend y se persiste en SQLite."""

    tipo_consulta: Literal["lugar", "actividad", "itinerario", "otro"]
    intereses: list[str]
    presupuesto_cop: int | None = None
    tiempo_disponible_horas: float | None = None
    zona_preferida: str | None = None
    zona_origen: Literal["usuario", "ubicacion", "no_indicada"] = "no_indicada"
    informacion_suficiente: bool
    preguntas_aclaracion: list[str]
    contradicciones: list[str]
    fuera_de_alcance: bool
    resumen: str
    recomendacion: str
    lugares_sugeridos: list[LugarSugerido]
    tramos: list[Tramo] = Field(default_factory=list)
    advertencias_verificacion: list[str] = Field(default_factory=list)


class ConfirmacionItinerario(BaseModel):
    """El guardado exige una confirmación explícita de la persona."""

    confirmado: bool = False
