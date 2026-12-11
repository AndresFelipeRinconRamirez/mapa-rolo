import csv
import io
import json
import math
import os
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from functools import lru_cache
from pathlib import Path

from google import genai
from google.genai import errors as gemini_errors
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
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
NOMINATIM_REVERSE_URL = "https://nominatim.openstreetmap.org/reverse"
USER_AGENT_NOMINATIM = "MapaRolo/1.0 (proyecto academico UNIMINUTO)"
BOGOTA_VIEWBOX = (-74.30, 4.90, -73.95, 4.40)
ORS_BASE_URL = "https://api.heigit.org/openrouteservice"
PERFILES_RUTA = ("foot-walking", "driving-car", "cycling-regular")
VELOCIDAD_ESTIMADA_KMH = {
    "foot-walking": 4.5,
    "cycling-regular": 15.0,
    "driving-car": 25.0,
}
_CACHE_GEOCODIFICACION = {}
_LOCK_GEOCODIFICACION = threading.Lock()
_LOCK_NOMINATIM = threading.Lock()
_ULTIMA_LLAMADA_NOMINATIM = 0.0
GEMINI_TIMEOUT_MS = 60_000
GEMINI_REINTENTOS = 2
GEMINI_ESPERAS_REINTENTO = (2.0, 5.0)


class ErrorGemini(RuntimeError):
    """Error controlado para que el orquestador pueda usar el modo demo."""

    def __init__(self, motivo, meta=None):
        super().__init__(motivo)
        self.motivo = motivo
        self.meta = dict(meta or {})


class ResultadoLugares(list):
    """Lista de lugares con un motivo legible cuando no hay coincidencias."""

    def __init__(self, lugares=(), motivo=""):
        super().__init__(lugares)
        self.motivo = motivo


def cliente():
    return genai.Client(api_key=os.environ["GEMINI_API_KEY"])


def _codigo_error_gemini(error):
    """Obtiene 429/503 sin depender de la versión concreta del SDK."""

    for atributo in ("code", "status_code", "status"):
        valor = getattr(error, atributo, None)
        try:
            if valor is not None:
                return int(valor)
        except (TypeError, ValueError):
            pass
    coincidencia = re.search(r"\b(429|503)\b", str(error))
    return int(coincidencia.group(1)) if coincidencia else None


def _meta_gemini(modelo, max_output_tokens, thinking_budget, inicio, reintentos):
    return {
        "modelo": modelo,
        "duracion_ms": int(round((time.perf_counter() - inicio) * 1000)),
        "tokens_entrada": None,
        "tokens_salida": None,
        "tokens_pensamiento": None,
        "reintentos": reintentos,
        "intentos": reintentos + 1,
        "max_output_tokens": max_output_tokens,
        "thinking_budget": thinking_budget,
        "timeout_ms": GEMINI_TIMEOUT_MS,
        "estado": "ok",
    }


def generar(
    instruccion,
    datos,
    esquema=None,
    imagen=None,
    *,
    max_output_tokens=800,
    thinking_budget=None,
    meta=None,
):
    """Genera contenido con timeout, límites y reintentos controlados."""

    modelo = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    if thinking_budget is None:
        try:
            thinking_budget = int(os.getenv("GEMINI_THINKING_BUDGET", "0"))
        except ValueError:
            thinking_budget = 0
    max_output_tokens = int(max_output_tokens)

    partes = [types.Part.from_text(text=json.dumps(datos, ensure_ascii=False))]
    if imagen:
        partes.append(types.Part.from_bytes(data=imagen[0], mime_type=imagen[1]))
    config = types.GenerateContentConfig(
        system_instruction=instruccion,
        response_mime_type="application/json" if esquema else "text/plain",
        response_schema=esquema,
        max_output_tokens=max_output_tokens,
        thinking_config=types.ThinkingConfig(thinking_budget=thinking_budget),
        http_options=types.HttpOptions(
            timeout=GEMINI_TIMEOUT_MS,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )

    inicio = time.perf_counter()
    reintentos = 0
    while True:
        try:
            with cliente() as c:
                r = c.models.generate_content(
                    model=modelo,
                    contents=partes,
                    config=config,
                )
            informacion = _meta_gemini(
                modelo,
                max_output_tokens,
                thinking_budget,
                inicio,
                reintentos,
            )
            uso = getattr(r, "usage_metadata", None)
            if uso is not None:
                informacion["tokens_entrada"] = getattr(uso, "prompt_token_count", None)
                informacion["tokens_salida"] = getattr(uso, "candidates_token_count", None)
                informacion["tokens_pensamiento"] = getattr(uso, "thoughts_token_count", None)
            if meta is not None:
                meta.clear()
                meta.update(informacion)
            return json.loads(r.text) if esquema else r.text
        except Exception as error:
            codigo = _codigo_error_gemini(error)
            if codigo in (429, 503) and reintentos < GEMINI_REINTENTOS:
                time.sleep(GEMINI_ESPERAS_REINTENTO[reintentos])
                reintentos += 1
                continue

            informacion = _meta_gemini(
                modelo,
                max_output_tokens,
                thinking_budget,
                inicio,
                reintentos,
            )
            informacion.update(
                {
                    "estado": "error",
                    "codigo": codigo,
                    "motivo": (
                        "Gemini no disponible (503)"
                        if codigo == 503
                        else "cupo de Gemini agotado (429)"
                        if codigo == 429
                        else f"Fallo de Gemini: {type(error).__name__}: {str(error)[:180]}"
                    ),
                }
            )
            if meta is not None:
                meta.clear()
                meta.update(informacion)
            raise ErrorGemini(informacion["motivo"], informacion) from error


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


def _en_bogota(lat, lon):
    return 4.0 <= lat <= 4.9 and -74.3 <= lon <= -73.9


def _motivo_nominatim(error):
    if isinstance(error, urllib.error.HTTPError):
        if error.code == 429:
            return "Nominatim limitó las solicitudes (HTTP 429)."
        return f"Nominatim respondió HTTP {error.code}."
    if isinstance(error, urllib.error.URLError):
        return f"Sin conexión con Nominatim: {error.reason}."
    if isinstance(error, TimeoutError):
        return "Timeout de Nominatim."
    return f"Error de Nominatim: {type(error).__name__}."


def _solicitar_nominatim(url):
    """Petición serializada para respetar el máximo de 1 solicitud por segundo."""

    global _ULTIMA_LLAMADA_NOMINATIM

    with _LOCK_NOMINATIM:
        espera = 1.0 - (time.monotonic() - _ULTIMA_LLAMADA_NOMINATIM)
        if espera > 0:
            time.sleep(espera)
        peticion = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT_NOMINATIM,
                "Accept": "application/json",
                "Accept-Language": "es",
            },
        )
        try:
            with urllib.request.urlopen(peticion, timeout=8) as respuesta:
                return json.load(respuesta)
        finally:
            _ULTIMA_LLAMADA_NOMINATIM = time.monotonic()


def _variantes_geocodificacion(consulta):
    base = _normalizar(consulta)
    variantes = {base}
    for prefijo in ("localidad ", "barrio ", "zona ", "centro "):
        if base.startswith(prefijo):
            variantes.add(base[len(prefijo):].strip())
    for sufijo in (" bogota colombia", " bogota", " colombia"):
        if base.endswith(sufijo):
            variantes.add(base[: -len(sufijo)].strip())
    return {variante for variante in variantes if variante}


def _centroide_dataset(consulta):
    """Busca la zona en el dataset antes de gastar una llamada a Nominatim."""

    variantes = _variantes_geocodificacion(consulta)
    coincidencias = []
    for lugar in _cargar_lugares():
        for campo in ("localidad", "barrio", "nombre"):
            if _normalizar(lugar.get(campo, "")) in variantes:
                coincidencias.append(lugar)
                break
    if not coincidencias:
        return None

    latitud = sum(float(lugar["latitud"]) for lugar in coincidencias) / len(coincidencias)
    longitud = sum(float(lugar["longitud"]) for lugar in coincidencias) / len(coincidencias)
    return {
        "estado": "ok",
        "nombre": consulta,
        "latitud": round(latitud, 6),
        "longitud": round(longitud, 6),
        "fuente": "Dataset propio Mapa Rolo (centroide de zona)",
        "coincidencias": len(coincidencias),
    }


def _es_localidad_conocida(consulta):
    variantes = _variantes_geocodificacion(consulta)
    return any(
        _normalizar(lugar.get("localidad", "")) in variantes
        for lugar in _cargar_lugares()
    )


def geocodificar_lugar(texto):
    """Geocodifica primero con el dataset propio y luego con Nominatim."""

    consulta = " ".join(str(texto or "").split())
    if not consulta:
        return {
            "estado": "error",
            "motivo": "No hay texto para geocodificar.",
            "fuente": "OpenStreetMap/Nominatim",
        }

    clave = _normalizar(consulta)
    if not clave:
        return {
            "estado": "error",
            "motivo": "El texto no contiene una dirección válida.",
            "fuente": "OpenStreetMap/Nominatim",
        }

    local = _centroide_dataset(consulta)
    if local:
        return local

    with _LOCK_GEOCODIFICACION:
        if clave in _CACHE_GEOCODIFICACION:
            return dict(_CACHE_GEOCODIFICACION[clave])

    consulta_nominatim = (
        f"Localidad {consulta}, Bogotá, Colombia"
        if _es_localidad_conocida(consulta)
        else f"{consulta}, Bogotá, Colombia"
    )
    url = NOMINATIM_URL + "?" + urllib.parse.urlencode({
        "q": consulta_nominatim,
        "format": "jsonv2",
        "limit": 1,
        "countrycodes": "co",
        "viewbox": ",".join(str(valor) for valor in BOGOTA_VIEWBOX),
        "bounded": 1,
        "addressdetails": 1,
    })
    try:
        resultados = _solicitar_nominatim(url)
        if not resultados:
            return {
                "estado": "error",
                "motivo": f"No se encontró «{consulta}» dentro de Bogotá.",
                "fuente": "OpenStreetMap/Nominatim",
            }
        primero = resultados[0]
        lat = float(primero["lat"])
        lon = float(primero["lon"])
        if not _en_bogota(lat, lon):
            return {
                "estado": "error",
                "motivo": f"«{consulta}» quedó fuera del área de Bogotá.",
                "fuente": "OpenStreetMap/Nominatim",
            }
        resultado = {
            "estado": "ok",
            "nombre": primero.get("display_name") or consulta,
            "latitud": round(lat, 6),
            "longitud": round(lon, 6),
            "fuente": "OpenStreetMap/Nominatim",
        }
        with _LOCK_GEOCODIFICACION:
            if len(_CACHE_GEOCODIFICACION) >= 200:
                _CACHE_GEOCODIFICACION.clear()
            _CACHE_GEOCODIFICACION[clave] = dict(resultado)
        return resultado
    except Exception as error:
        return {
            "estado": "error",
            "motivo": _motivo_nominatim(error),
            "fuente": "OpenStreetMap/Nominatim",
        }


def _coordenadas(valor):
    if isinstance(valor, dict):
        lat = valor.get("latitud", valor.get("lat"))
        lon = valor.get("longitud", valor.get("lon", valor.get("lng")))
    elif isinstance(valor, (tuple, list)) and len(valor) >= 2:
        lat, lon = valor[0], valor[1]
    else:
        raise ValueError("se esperaba (latitud, longitud)")
    try:
        lat = float(lat)
        lon = float(lon)
    except (TypeError, ValueError) as error:
        raise ValueError("coordenadas no numéricas") from error
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("coordenadas fuera de rango")
    return lat, lon


def _haversine_km(lat1, lon1, lat2, lon2):
    radio_tierra = 6371.0088
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * radio_tierra * math.asin(math.sqrt(a))


def _motivo_ors(error):
    if isinstance(error, urllib.error.HTTPError):
        if error.code in (401, 403):
            return "clave inválida o sin permiso"
        if error.code == 410:
            return "URL del servicio obsoleta"
        if error.code == 429:
            return "límite de cuota excedido"
        return f"OpenRouteService respondió HTTP {error.code}."
    if isinstance(error, TimeoutError):
        return "tiempo agotado"
    if isinstance(error, urllib.error.URLError):
        razon = str(error.reason)
        if isinstance(error.reason, TimeoutError) or "timed out" in razon.lower():
            return "tiempo agotado"
        return f"Sin conexión con OpenRouteService: {error.reason}."
    if "timed out" in str(error).lower():
        return "tiempo agotado"
    return f"Error de OpenRouteService: {type(error).__name__}."


def _ruta_estimada(origen, destino, perfil, motivo):
    lat1, lon1 = _coordenadas(origen)
    lat2, lon2 = _coordenadas(destino)
    distancia = _haversine_km(lat1, lon1, lat2, lon2)
    velocidad = VELOCIDAD_ESTIMADA_KMH.get(perfil, 4.5)
    duracion = (distancia / velocidad) * 60
    return {
        "estado": "estimado",
        "distancia_km": round(distancia, 2),
        "duracion_min": round(duracion, 1),
        "perfil": perfil,
        "fuente": "Haversine (estimación en línea recta, no ruta real)",
        "motivo": motivo,
        "estimacion": "estimación en línea recta, no ruta real",
        "velocidad_kmh": velocidad,
    }


def _error_ruta(perfil, motivo):
    return {
        "estado": "error",
        "distancia_km": None,
        "duracion_min": None,
        "perfil": perfil,
        "fuente": "OpenRouteService",
        "motivo": motivo,
    }


def _ors_url(recurso, perfil):
    """Construye una URL de ORS respetando ORS_BASE_URL si está configurada."""

    base = ((os.getenv("ORS_BASE_URL") or "").strip() or ORS_BASE_URL).rstrip("/")
    return f"{base}/v2/{recurso}/{perfil}"


def _solicitar_ors(url, payload):
    clave = (os.getenv("ORS_API_KEY") or "").strip()
    if not clave:
        raise ValueError("ORS_API_KEY no configurada")
    peticion = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": clave,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(peticion, timeout=10) as respuesta:
        return json.load(respuesta)


def calcular_ruta(origen, destino, perfil="foot-walking"):
    """Calcula una ruta real con ORS o una estimación Haversine si falla."""

    perfil = str(perfil or "foot-walking").strip().lower()
    if perfil not in PERFILES_RUTA:
        return _error_ruta(perfil, f"Perfil no válido: {perfil}.")
    try:
        lat1, lon1 = _coordenadas(origen)
        lat2, lon2 = _coordenadas(destino)
    except ValueError as error:
        return _error_ruta(perfil, f"Coordenadas inválidas: {error}.")

    if not (os.getenv("ORS_API_KEY") or "").strip():
        return _ruta_estimada(
            (lat1, lon1),
            (lat2, lon2),
            perfil,
            "ORS_API_KEY no configurada; se usa una estimación en línea recta.",
        )

    try:
        respuesta = _solicitar_ors(
            _ors_url("directions", perfil),
            {"coordinates": [[lon1, lat1], [lon2, lat2]]},
        )
        rutas = respuesta.get("routes") or []
        if not rutas:
            raise ValueError("respuesta sin routes")
        resumen = rutas[0].get("summary") or {}
        distancia = float(resumen["distance"]) / 1000
        duracion = float(resumen["duration"]) / 60
        return {
            "estado": "ok",
            "distancia_km": round(distancia, 2),
            "duracion_min": round(duracion, 1),
            "perfil": perfil,
            "fuente": "OpenRouteService",
        }
    except Exception as error:
        return _ruta_estimada(
            (lat1, lon1),
            (lat2, lon2),
            perfil,
            _motivo_ors(error),
        )


def calcular_distancias(origen, destinos, perfil="foot-walking"):
    """Calcula distancias a varios destinos; devuelve una lista de resultados."""

    perfil = str(perfil or "foot-walking").strip().lower()
    destinos = list(destinos or [])
    if perfil not in PERFILES_RUTA:
        return [
            {**_error_ruta(perfil, f"Perfil no válido: {perfil}."), "destino": destino}
            for destino in destinos
        ]
    if not destinos:
        return []
    try:
        lat_origen, lon_origen = _coordenadas(origen)
        coordenadas_destino = [_coordenadas(destino) for destino in destinos]
    except ValueError as error:
        return [
            {**_error_ruta(perfil, f"Coordenadas inválidas: {error}."), "destino": destino}
            for destino in destinos
        ]

    if not (os.getenv("ORS_API_KEY") or "").strip():
        return [
            {
                **_ruta_estimada(
                    (lat_origen, lon_origen),
                    destino,
                    perfil,
                    "ORS_API_KEY no configurada; se usa una estimación en línea recta.",
                ),
                "destino": destino_original,
            }
            for destino, destino_original in zip(coordenadas_destino, destinos)
        ]

    try:
        respuesta = _solicitar_ors(
            _ors_url("matrix", perfil),
            {
                "locations": [
                    [lon_origen, lat_origen],
                    *[[lon, lat] for lat, lon in coordenadas_destino],
                ],
                "sources": [0],
                "destinations": list(range(1, len(coordenadas_destino) + 1)),
                "metrics": ["distance", "duration"],
            },
        )
        distancias = (respuesta.get("distances") or [[]])[0]
        duraciones = (respuesta.get("durations") or [[]])[0]
    except Exception as error:
        motivo = _motivo_ors(error)
        return [
            {
                **_ruta_estimada((lat_origen, lon_origen), destino, perfil, motivo),
                "destino": destino_original,
            }
            for destino, destino_original in zip(coordenadas_destino, destinos)
        ]

    resultados = []
    for indice, (destino, destino_original) in enumerate(zip(coordenadas_destino, destinos)):
        if (
            indice < len(distancias)
            and indice < len(duraciones)
            and distancias[indice] is not None
            and duraciones[indice] is not None
        ):
            resultados.append({
                "estado": "ok",
                "distancia_km": round(float(distancias[indice]) / 1000, 2),
                "duracion_min": round(float(duraciones[indice]) / 60, 1),
                "perfil": perfil,
                "fuente": "OpenRouteService",
                "destino": destino_original,
            })
        else:
            resultados.append({
                **_ruta_estimada(
                    (lat_origen, lon_origen),
                    destino,
                    perfil,
                    "OpenRouteService no devolvió ruta para este destino.",
                ),
                "destino": destino_original,
            })
    return resultados


def perfil_desde_texto(texto):
    normal = _normalizar(texto)
    if re.search(r"\b(bici|bicicleta|bicicletas|ciclovia|cicloruta)\b", normal):
        return "cycling-regular"
    if re.search(r"\b(carro|auto|automovil|conducir|vehiculo|vehiculos|taxi)\b", normal):
        return "driving-car"
    return "foot-walking"


def _dato_lugar(lugar, clave):
    if isinstance(lugar, dict):
        return lugar.get(clave)
    return getattr(lugar, clave, None)


def ordenar_y_calcular_tramos(lugares, perfil="foot-walking"):
    """Ordena paradas por cercanía y calcula tramos consecutivos.

    ``lugares`` debe contener diccionarios con nombre, latitud y longitud.
    Retorna (lugares_ordenados, tramos, trazas). Si hay menos de dos
    coordenadas válidas, conserva el orden y no calcula tramos.
    """

    lugares = list(lugares or [])
    perfil = str(perfil or "foot-walking").strip().lower()
    if perfil not in PERFILES_RUTA:
        perfil = "foot-walking"

    validos = []
    indices_validos = set()
    for indice, lugar in enumerate(lugares):
        nombre = str(_dato_lugar(lugar, "nombre") or "").strip()
        try:
            lat = float(_dato_lugar(lugar, "latitud"))
            lon = float(_dato_lugar(lugar, "longitud"))
        except (TypeError, ValueError):
            continue
        if not nombre or not _en_bogota(lat, lon):
            continue
        copia = dict(lugar) if isinstance(lugar, dict) else {
            "nombre": nombre,
            "latitud": lat,
            "longitud": lon,
        }
        copia["nombre"] = nombre
        copia["latitud"] = lat
        copia["longitud"] = lon
        validos.append(copia)
        indices_validos.add(indice)

    if len(validos) < 2:
        return lugares, [], []

    ordenados = [validos[0]]
    pendientes = validos[1:]
    while pendientes:
        actual = ordenados[-1]
        siguiente = min(
            pendientes,
            key=lambda lugar: _haversine_km(
                actual["latitud"],
                actual["longitud"],
                lugar["latitud"],
                lugar["longitud"],
            ),
        )
        ordenados.append(siguiente)
        pendientes.remove(siguiente)

    tramos = []
    trazas = []
    for desde, hasta in zip(ordenados, ordenados[1:]):
        inicio = time.perf_counter()
        resultado = calcular_ruta(
            (desde["latitud"], desde["longitud"]),
            (hasta["latitud"], hasta["longitud"]),
            perfil,
        )
        duracion_ms = int(round((time.perf_counter() - inicio) * 1000))
        tramo = {
            "desde": desde["nombre"],
            "hasta": hasta["nombre"],
            "distancia_km": resultado.get("distancia_km"),
            "duracion_min": resultado.get("duracion_min"),
            "perfil": resultado.get("perfil", perfil),
            "estado": resultado.get("estado", "error"),
            "fuente": resultado.get("fuente", "OpenRouteService"),
        }
        tramos.append(tramo)
        trazas.append({
            "herramienta": "ruta",
            "parametros": {
                "origen": desde["nombre"],
                "destino": hasta["nombre"],
                "perfil": perfil,
            },
            "estado": tramo["estado"],
            "duracion_ms": duracion_ms,
            "resultado": tramo,
            "motivo": resultado.get("motivo", ""),
        })

    restantes = [
        lugar for indice, lugar in enumerate(lugares) if indice not in indices_validos
    ]
    return [*ordenados, *restantes], tramos, trazas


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
    """Geocodificación inversa con el mismo límite y User-Agent de Nominatim."""

    try:
        lat = float(lat)
        lon = float(lon)
    except (TypeError, ValueError):
        return {
            "estado": "error",
            "motivo": "Coordenadas inválidas.",
            "fuente": "OpenStreetMap/Nominatim",
        }
    url = NOMINATIM_REVERSE_URL + "?" + urllib.parse.urlencode(
        dict(lat=lat, lon=lon, format="jsonv2", zoom=18, addressdetails=1)
    )
    try:
        datos = _solicitar_nominatim(url)
        direccion = datos.get("display_name")
        if not direccion:
            return {
                "estado": "error",
                "motivo": "Nominatim no devolvió una dirección.",
                "lat": lat,
                "lon": lon,
                "fuente": "OpenStreetMap/Nominatim",
            }
        return {
            "estado": "ok",
            "direccion": direccion,
            "lat": lat,
            "lon": lon,
            "fuente": "OpenStreetMap/Nominatim",
        }
    except Exception as error:
        return {
            "estado": "error",
            "motivo": _motivo_nominatim(error),
            "lat": lat,
            "lon": lon,
            "fuente": "OpenStreetMap/Nominatim",
        }
