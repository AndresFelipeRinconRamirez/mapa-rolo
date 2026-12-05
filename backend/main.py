from __future__ import annotations

import os
from pathlib import Path
from typing import Literal
from threading import Lock

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

load_dotenv(Path(__file__).resolve().parent / ".env")

app = FastAPI(title="Nexo | Centro de soporte", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class CaseRequest(BaseModel):
    subject: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=8, max_length=3000)


class Analysis(BaseModel):
    category: str
    priority: Literal["Baja", "Media", "Alta"]
    summary: str
    recommendation: str
    needs_clarification: bool
    clarifying_question: str


def demo_analysis(subject: str, description: str) -> Analysis:
    text = f"{subject} {description}".lower()
    if any(word in text for word in ("wifi", "wi-fi", "internet", "red", "conexión")):
        category, priority = "Conectividad", "Media"
        recommendation = "Comprueba si otros equipos presentan la misma falla y registra cuándo ocurre. No compartas contraseñas."
    elif any(word in text for word in ("contraseña", "clave", "cuenta", "acceso")):
        category, priority = "Acceso a cuenta", "Alta"
        recommendation = "Usa el canal institucional de recuperación y no compartas tu contraseña."
    elif any(word in text for word in ("lento", "bloqueado", "pantalla", "equipo")):
        category, priority = "Equipo de cómputo", "Media"
        recommendation = "Registra el mensaje de error y cuándo comenzó la falla. Solicita una revisión técnica."
    else:
        category, priority = "Soporte general", "Media"
        recommendation = "Describe el mensaje de error y los pasos que realizaste antes de la falla."
    return Analysis(
        category=category,
        priority=priority,
        summary=f"Reporte recibido: {description.strip()}",
        recommendation=recommendation,
        needs_clarification=len(description.split()) < 8,
        clarifying_question="¿Puedes indicar cuándo comenzó y qué estabas intentando hacer?" if len(description.split()) < 8 else "",
    )


def analyze_with_gemini(subject: str, description: str) -> Analysis:
    from google import genai

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    prompt = (
        "Analiza este reporte de soporte técnico en español. No inventes hechos ni solicites contraseñas. "
        "Prioridad debe ser Baja, Media o Alta. La recomendación debe ser segura y breve. "
        "Si faltan datos para orientar, indica needs_clarification=true y formula una pregunta.\n"
        f"Asunto: {subject}\nDescripción: {description}"
    )
    interaction = client.interactions.create(
        model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
        input=prompt,
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": Analysis.model_json_schema(),
        },
    )
    return Analysis.model_validate_json(interaction.output_text)


# Almacenamiento temporal: se pierde al reiniciar el servidor.
reportes = []
reportes_lock = Lock()


@app.get("/api/health")
def health():
    return {"status": "ok", "ai_mode": "gemini_configured" if os.getenv("GEMINI_API_KEY") else "demo"}


@app.post("/api/analyze")
def analyze(request: CaseRequest):
    warning = None
    if not os.getenv("GEMINI_API_KEY"):
        result = demo_analysis(request.subject, request.description)
        mode = "demo"
    else:
        try:
            result = analyze_with_gemini(request.subject, request.description)
            mode = "gemini"
        except Exception:
            result = demo_analysis(request.subject, request.description)
            mode = "demo_fallback"
            warning = "Gemini no respondió. Se muestra un análisis de demostración."

    respuesta = {"analysis": result.model_dump(), "mode": mode}
    if warning:
        respuesta["warning"] = warning

    # Guardar una copia del análisis y los datos originales.
    with reportes_lock:
        reporte = {
            "id": len(reportes) + 1,
            "subject": request.subject,
            "description": request.description,
            **respuesta,
        }
        reportes.append(reporte)
    return respuesta


@app.get("/api/reportes")
def consultar_reportes():
    with reportes_lock:
        return list(reportes)
