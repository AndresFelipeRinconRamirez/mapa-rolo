import csv
import io
import json
import math
import os
import re
import unicodedata
import urllib.parse
import urllib.request
from functools import lru_cache
from pathlib import Path

from google import genai
from google.genai import types
from pypdf import PdfReader

from almacen import conectar

DATOS = Path(__file__).parent / "datos"
COSTOS = {"gratis": 0, "bajo": 1, "medio": 2, "alto": 3}
CATEGORIAS_POR_INTERES = {
    "museo": {"museo"},
    "arte": {"museo", "cultura"},
    "historia": {"historia", "museo", "cultura"},
    "historico": {"historia", "museo", "cultura"},
    "cultura": {"cultura", "museo", "historia"},
    "naturaleza": {"naturaleza", "parque", "mirador"},
    "parque": {"parque", "naturaleza"},
    "mirador": {"mirador", "parque"},
    "gastronomia": {"gastronomia"},
    "comida": {"gastronomia"},
    "compra": {"compras"},
    "compras": {"compras"},
    "arquitectura": {"cultura", "historia", "museo"},
}
ALIAS_ZONA = {
    "centro de bogota": {"santa fe", "la candelaria"},
    "centro historico": {"santa fe", "la candelaria"},
}


class ResultadoLugares(list):
    """Lista de lugares con un motivo legible cuando no hay coincidencias."""

    def __init__(self, lugares=(), motivo=""):
        super().__init__(lugares)
        self.motivo = motivo


def cliente():
    return genai.Client(api_key=os.environ["GEMINI_API_KEY"])


def generar(instruccion, datos, esquema=None, imagen=None):
    partes = [types.Part.from_text(text=json.dumps(datos, ensure_ascii=False))]
    if imagen:
        partes.append(types.Part.from_bytes(data=imagen[0], mime_type=imagen[1]))
    config = types.GenerateContentConfig(
        system_instruction=instruccion,
        response_mime_type="application/json" if esquema else "text/plain",
        response_schema=esquema,
    )
    with cliente() as c:
        r = c.models.generate_content(
            model=os.environ["GEMINI_MODEL"],
            contents=partes,
            config=config,
        )
    return json.loads(r.text) if esquema else r.text


def embedding(texto, tarea):
    with cliente() as c:
        r = c.models.embed_content(
            model=os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"),
            contents=texto,
            config=types.EmbedContentConfig(task_type=tarea),
        )
    return r.embeddings[0].values


def _sin_acentos(texto):
    return "".join(
        letra for letra in unicodedata.normalize("NFKD", str(texto))
        if not unicodedata.combining(letra)
    )


def _normalizar(texto):
    limpio = _sin_acentos(texto).lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", limpio).split())


def _raiz(palabra):
    if len(palabra) > 4 and palabra.endswith("es"):
        return palabra[:-2]
    if len(palabra) > 3 and palabra.endswith("s"):
        return palabra[:-1]
    return palabra


def _tokens(texto):
    return {_raiz(palabra) for palabra in _normalizar(texto).split()}


def _categorias_objetivo(interes):
    objetivos = set()
    for palabra in _normalizar(interes).split():
        clave = _raiz(palabra)
        categorias = CATEGORIAS_POR_INTERES.get(clave)
        if categorias:
            objetivos.update(_raiz(categoria) for categoria in categorias)
        else:
            objetivos.add(clave)
    return objetivos


@lru_cache(maxsize=1)
def _cargar_lugares():
    ruta = DATOS / "lugares_bogota.csv"
    if not ruta.exists():
        return ()
    lugares = []
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        for fila in csv.DictReader(archivo):
            try:
                lugar = {
                    "id": int(fila["id"]),
                    "nombre": fila["nombre"].strip(),
                    "categoria": fila["categoria"].strip().lower(),
                    "localidad": fila["localidad"].strip(),
                    "barrio": fila["barrio"].strip(),
                    "latitud": float(fila["latitud"]),
                    "longitud": float(fila["longitud"]),
                    "descripcion": fila["descripcion"].strip(),
                    "nivel_costo": fila["nivel_costo"].strip().lower(),
                    "duracion": float(fila["duracion_recomendada_horas"]),
                    "ideal_para": fila["ideal_para"].strip(),
                    "fuente": f"lugares_bogota.csv - {fila['fuente'].strip()}",
                }
            except (KeyError, TypeError, ValueError):
                continue
            if lugar["nivel_costo"] in COSTOS:
                lugares.append(lugar)
    return tuple(lugares)


def _coincide_zona(lugar, localidad):
    consulta = _normalizar(localidad)
    if not consulta:
        return True
    valores = {_normalizar(lugar["localidad"]), _normalizar(lugar["barrio"])}
    if consulta in valores:
        return True
    if any(valor and (consulta in valor or valor in consulta) for valor in valores):
        return True
    return bool(ALIAS_ZONA.get(consulta, set()) & valores)


def _coincide_ideal(lugar, ideal_para):
    return bool(_tokens(lugar["ideal_para"]) & _tokens(ideal_para))


def _puntuar(lugar, intereses):
    if not intereses:
        return 0
    puntaje = 0
    categoria = _tokens(lugar["categoria"])
    nombre = _tokens(lugar["nombre"])
    descripcion = _tokens(lugar["descripcion"])
    zona = _tokens(f"{lugar['localidad']} {lugar['barrio']}")
    for interes in intereses:
        propios = _tokens(interes)
        if categoria & _categorias_objetivo(interes):
            puntaje += 6
            if categoria & propios:
                puntaje += 2
        elif propios and propios <= nombre:
            puntaje += 4
        elif propios and propios <= descripcion:
            puntaje += 3
        elif propios and propios <= zona:
            puntaje += 1
    return puntaje


def consultar_lugares(
    intereses,
    localidad=None,
    nivel_costo_max=None,
    duracion_max_horas=None,
    ideal_para=None,
    limite=6,
):
    """Consulta el dataset propio sin Gemini ni red.

    Devuelve una lista de lugares. Si no hay coincidencias, la lista queda vacía
    y el atributo ``motivo`` explica qué filtros no tuvieron resultados.
    """

    intereses = [str(interes).strip() for interes in (intereses or []) if str(interes).strip()]
    lugares = list(_cargar_lugares())
    if not lugares:
        return ResultadoLugares([], "No se encontró backend/datos/lugares_bogota.csv o está vacío.")

    costo_max = None
    if nivel_costo_max:
        clave_costo = _normalizar(nivel_costo_max)
        if clave_costo not in COSTOS:
            return ResultadoLugares([], f"Nivel de costo no válido: {nivel_costo_max}.")
        costo_max = COSTOS[clave_costo]

    duracion = None
    if duracion_max_horas is not None:
        try:
            duracion = float(duracion_max_horas)
        except (TypeError, ValueError):
            return ResultadoLugares([], f"Duración no válida: {duracion_max_horas}.")
        if duracion <= 0:
            return ResultadoLugares([], "La duración máxima debe ser mayor que cero.")

    try:
        limite = max(1, min(int(limite), 50))
    except (TypeError, ValueError):
        limite = 6

    seleccion = []
    for lugar in lugares:
        if localidad and not _coincide_zona(lugar, localidad):
            continue
        if costo_max is not None and COSTOS.get(lugar["nivel_costo"], 99) > costo_max:
            continue
        if duracion is not None and lugar["duracion"] > duracion:
            continue
        if ideal_para and not _coincide_ideal(lugar, ideal_para):
            continue
        puntaje = _puntuar(lugar, intereses)
        if intereses and puntaje <= 0:
            continue
        seleccion.append((puntaje, lugar))

    seleccion.sort(
        key=lambda item: (
            -item[0],
            COSTOS.get(item[1]["nivel_costo"], 99),
            item[1]["duracion"],
            item[1]["id"],
        )
    )
    resultados = [{**lugar} for _, lugar in seleccion[:limite]]
    if resultados:
        return ResultadoLugares(resultados)

    filtros = []
    if intereses:
        filtros.append("intereses: " + ", ".join(intereses))
    if localidad:
        filtros.append("localidad o zona: " + str(localidad))
    if nivel_costo_max:
        filtros.append("costo máximo: " + str(nivel_costo_max))
    if duracion is not None:
        filtros.append(f"duración máxima: {duracion:g} h")
    if ideal_para:
        filtros.append("ideal para: " + str(ideal_para))
    detalle = "; ".join(filtros) if filtros else "sin filtros"
    return ResultadoLugares([], f"No hay lugares del dataset que cumplan {detalle}.")


def _fragmentos_csv(nombre, contenido):
    texto = contenido.decode("utf-8-sig")
    filas = list(csv.DictReader(io.StringIO(texto)))
    if not filas:
        raise ValueError("CSV sin filas")
    fragmentos = []
    for numero, fila in enumerate(filas, start=1):
        partes = [f"{nombre} - fila {numero}."]
        for clave, valor in fila.items():
            if clave and valor and str(valor).strip():
                partes.append(f"{clave}: {str(valor).strip()}")
        fragmentos.append("; ".join(partes))
    return fragmentos


def indexar(nombre, contenido):
    if nombre.lower().endswith(".pdf"):
        texto = "\n".join(
            pagina.extract_text() or "" for pagina in PdfReader(io.BytesIO(contenido)).pages
        )
        texto = " ".join(texto.split())
        if not texto:
            raise ValueError("Documento sin texto extraíble")
        if len(texto) > 60000:
            raise ValueError("Máximo 60000 caracteres extraídos")
        trozos = [texto[i:i + 1000] for i in range(0, len(texto), 850)]
    elif nombre.lower().endswith(".csv"):
        trozos = _fragmentos_csv(nombre, contenido)
        if len(trozos) > 300:
            raise ValueError("Máximo 300 filas de CSV")
        if sum(len(trozo) for trozo in trozos) > 60000:
            raise ValueError("Máximo 60000 caracteres extraídos")
    else:
        texto = contenido.decode("utf-8-sig")
        texto = " ".join(texto.split())
        if not texto:
            raise ValueError("Documento sin texto extraíble")
        if len(texto) > 60000:
            raise ValueError("Máximo 60000 caracteres extraídos")
        trozos = [texto[i:i + 1000] for i in range(0, len(texto), 850)]

    trozos = [trozo for trozo in trozos if trozo.strip()]
    if not trozos:
        raise ValueError("Documento sin texto extraíble")

    modelo = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
    filas = [
        (nombre, trozo, json.dumps(embedding(trozo, "RETRIEVAL_DOCUMENT")), modelo)
        for trozo in trozos
    ]
    with conectar() as c:
        c.execute("DELETE FROM fragmentos WHERE fuente=?", (nombre,))
        c.executemany(
            "INSERT INTO fragmentos(fuente,texto,vector,modelo) VALUES (?,?,?,?)",
            filas,
        )
    return len(filas)


def _fuente_indexada(nombre):
    with conectar() as c:
        return c.execute(
            "SELECT 1 FROM fragmentos WHERE fuente=? LIMIT 1", (nombre,)
        ).fetchone() is not None


def indexar_datos_iniciales():
    """Indexa la guía y el CSV propios si Gemini está configurado.

    Si no hay API key, no hace ninguna llamada de red y no interrumpe el arranque.
    """

    if not os.getenv("GEMINI_API_KEY"):
        return {"indexado": {}, "omitido": "sin GEMINI_API_KEY"}
    resultados = {}
    for nombre in ("guia_bogota.txt", "lugares_bogota.csv"):
        ruta = DATOS / nombre
        if not ruta.exists() or _fuente_indexada(nombre):
            continue
        try:
            resultados[nombre] = indexar(nombre, ruta.read_bytes())
        except Exception as e:
            resultados[nombre] = f"error: {type(e).__name__}"
    return {"indexado": resultados, "omitido": None}


def recuperar(consulta):
    with conectar() as c:
        filas = list(
            c.execute(
                "SELECT * FROM fragmentos WHERE modelo=?",
                (os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"),),
            )
        )
    if not filas:
        return []
    q = embedding(consulta, "RETRIEVAL_QUERY")

    def similitud(vector):
        return sum(a * b for a, b in zip(q, vector)) / (
            math.sqrt(sum(a * a for a in q)) * math.sqrt(sum(b * b for b in vector)) or 1
        )

    resultados = [
        dict(
            id=fila["id"],
            fuente=fila["fuente"],
            texto=fila["texto"],
            similitud=similitud(json.loads(fila["vector"])),
        )
        for fila in filas
    ]
    return sorted(resultados, key=lambda fila: fila["similitud"], reverse=True)[:4]


def nivel_costo_para_presupuesto(presupuesto, texto=""):
    """Traduce un presupuesto numérico o cualitativo a nivel_costo_max."""

    valor = None
    if presupuesto is not None:
        try:
            valor = float(presupuesto)
        except (TypeError, ValueError):
            valor = None
    if valor is not None:
        if valor <= 0:
            return "gratis"
        if valor < 80000:
            return "bajo"
        if valor < 250000:
            return "medio"
        return "alto"

    normal = _normalizar(texto)
    if any(
        frase in normal
        for frase in ("presupuesto bajo", "bajo presupuesto", "economico", "barato", "poco dinero")
    ):
        return "bajo"
    if any(frase in normal for frase in ("presupuesto medio", "gama media")):
        return "medio"
    if any(frase in normal for frase in ("presupuesto alto", "lujo", "lujoso", "premium", "alta gama")):
        return "alto"
    return None


def ideal_para_desde_texto(texto):
    normal = _normalizar(texto)
    if re.search(r"\bpareja\b|\bromantic", normal):
        return "pareja"
    if re.search(r"\bfamilia\b|\bnin[oa]s?\b", normal):
        return "familia"
    if re.search(r"\bsolo\b|\bsola\b", normal):
        return "solo"
    if re.search(r"\bamigos\b|\bgrupo\b", normal):
        return "grupo"
    return None


def clima_bogota():
    url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
        "latitude": 4.711,
        "longitude": -74.0721,
        "current": "temperature_2m,precipitation,weather_code",
        "timezone": "America/Bogota",
    })
    with urllib.request.urlopen(url, timeout=8) as r:
        actual = json.load(r).get("current", {})
    codigo = actual.get("weather_code")
    descripciones = {
        0: "Despejado", 1: "Mayormente despejado", 2: "Parcialmente nublado", 3: "Nublado",
        45: "Niebla", 48: "Niebla con escarcha", 51: "Llovizna ligera", 53: "Llovizna moderada",
        55: "Llovizna intensa", 61: "Lluvia ligera", 63: "Lluvia moderada", 65: "Lluvia intensa",
        71: "Nieve ligera", 73: "Nieve moderada", 75: "Nieve intensa", 80: "Chubascos ligeros",
        81: "Chubascos moderados", 82: "Chubascos intensos", 95: "Tormenta", 96: "Tormenta con granizo",
        99: "Tormenta fuerte con granizo",
    }
    return {
        "descripcion": descripciones.get(codigo, "Condición no interpretada"),
        "temperatura_c": actual.get("temperature_2m"),
        "precipitacion_mm": actual.get("precipitation"),
        "codigo_clima": codigo,
        "hora": actual.get("time"),
        "fuente": "Open-Meteo",
    }


def ubicacion(lat, lon):
    url = "https://nominatim.openstreetmap.org/reverse?" + urllib.parse.urlencode(
        dict(lat=lat, lon=lon, format="jsonv2")
    )
    with urllib.request.urlopen(
        urllib.request.Request(
            url,
            headers={"User-Agent": "MapaRolo/1.0 (actividad universitaria)"},
        ),
        timeout=8,
    ) as r:
        return json.load(r).get("display_name", "No disponible")
