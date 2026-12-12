# Mapa Rolo

**Planificador inteligente de experiencias turísticas en Bogotá**, con análisis multimodal, RAG, herramientas, geolocalización y agentes coordinados por un orquestador.

Actividad entregable y experiencial · Unidad III · Inteligencia Artificial · UNIMINUTO

## 1. Información general

| Campo | Detalle |
|---|---|
| **Caso seleccionado** | Caso 2: Turismo y planificación de experiencias |
| **Alcance** | Ciudad de Bogotá, Colombia |
| **Integrante** | Andres Felipe Rincon Ramirez (trabajo individual) |
| **Institución** | UNIMINUTO, Facultad de Ingeniería |
| **Sustentación** | Sábado 12 de diciembre de 2026 |

## 2. Descripción

Mapa Rolo es una aplicación web de **apoyo a la decisión** para turistas y residentes que quieren planear una salida por Bogotá. La persona describe qué quiere hacer (intereses, presupuesto en COP, tiempo disponible, zona y número de personas), puede adjuntar una imagen (la foto de un lugar o un folleto) y puede compartir su ubicación. El sistema responde con un plan estructurado en JSON: tipo de consulta, intereses, presupuesto, tiempo, zona, lugares sugeridos con su fuente, recorrido con distancias entre paradas y recomendaciones.

No es un chatbot convencional. El sistema:

- analiza **texto e imagen** con un modelo multimodal y responde con un **esquema JSON validado**;
- detecta **información insuficiente, contradictoria o ajena al caso** y pide aclaraciones en lugar de inventar;
- usa **datos propios** (dataset de lugares de Bogotá y una guía) y **documentos cargados por el usuario** mediante **RAG**;
- consulta **servicios externos reales** (OpenStreetMap/Nominatim, OpenRouteService y Open-Meteo);
- coordina **tres agentes especializados** mediante un **orquestador que toma decisiones** durante el flujo;
- ejecuta una **acción verificable** (guardar el itinerario) solo tras la **confirmación del usuario**;
- mantiene un **chat contextual** con memoria sobre cada plan;
- **persiste** casos, análisis, conversaciones, itinerarios y la **traza** de cada procesamiento en SQLite.

El propósito es **informativo y de apoyo a la decisión**. No hay pagos, compras ni reservas, y todas las recomendaciones invitan a verificar horarios, tarifas y disponibilidad en canales oficiales.

## 3. Arquitectura

```
┌──────────────────────┐        ┌───────────────────────────────────────────────┐
│  Frontend            │  HTTP  │  Backend FastAPI                              │
│  React 19 + Vite     │ ─────▶ │  main.py (API, validación, guardado)          │
│  Formulario, plan,   │ ◀───── │        │                                      │
│  traza, chat,        │  JSON  │        ▼                                      │
│  historial, modal    │        │  orquestador.py  ──decide──┐                  │
└──────────────────────┘        │        │                   │                  │
                                │   ┌────▼─────┐  ┌──────────▼──┐  ┌──────────┐ │
                                │   │ Analista │─▶│ Herramientas│─▶│Planifica-│ │
                                │   │ (Gemini) │  │             │  │dor(Gemini)│ │
                                │   └──────────┘  └─────────────┘  └────┬─────┘ │
                                │                                       ▼       │
                                │                               ┌──────────────┐│
                                │                               │ Verificador  ││
                                │                               │(det.+Gemini) ││
                                │                               └──────────────┘│
                                └──────────┬──────────────────────┬─────────────┘
                                           ▼                      ▼
                              ┌────────────────────┐   ┌───────────────────────────┐
                              │ SQLite             │   │ Fuentes y servicios       │
                              │ reportes, mensajes,│   │ CSV propio, guía TXT, RAG │
                              │ fragmentos,        │   │ Nominatim, ORS, Open-Meteo│
                              │ itinerarios        │   │ Gemini (análisis+embeddings)
                              └────────────────────┘   └───────────────────────────┘
```

**Componentes implementados**

| Capa | Descripción |
|---|---|
| Interfaz web | React 19 + Vite. Formulario del plan, resultado estructurado, trazabilidad por pasos, modal de confirmación, chat de seguimiento, historial de planes e itinerarios guardados. |
| Backend | FastAPI. Validación con Pydantic, endpoints REST, CORS restringido, límites de tamaño y tipo de archivo. |
| Modelo de IA | Google Gemini (texto, imagen y salida estructurada) y `gemini-embedding-001` para el RAG. |
| Fuentes de conocimiento | Dataset propio `lugares_bogota.csv`, guía `guia_bogota.txt` y documentos subidos por el usuario (PDF, TXT, CSV). |
| Herramientas | `lugares`, `rag`, `clima`, `ubicacion`, `geocodificar`, `ruta` y la acción `guardar_itinerario`. |
| Agentes | Analista, Planificador y Verificador. |
| Orquestador | `orquestador.py`: decide el orden, las condiciones y los reintentos del flujo. |
| Almacenamiento | SQLite (`reportes`, `fragmentos`, `mensajes`, `itinerarios`). |

## 4. Tecnologías

- **Frontend:** React 19, Vite, CSS propio.
- **Backend:** Python, FastAPI, Uvicorn, Pydantic, SDK `google-genai`, pypdf.
- **IA:** Gemini (modelo configurable con `GEMINI_MODEL`) y `gemini-embedding-001`.
- **Servicios externos:** OpenStreetMap/Nominatim, OpenRouteService (API en `api.heigit.org`) y Open-Meteo.
- **Persistencia:** SQLite.
- **Pruebas:** pytest (dependencia solo de desarrollo).

### Justificación del modelo

Se eligió **Gemini** por estas razones:

- **Multimodalidad:** un solo modelo recibe texto e imagen, que es un requisito de la actividad.
- **Salida estructurada:** admite un esquema JSON, lo que permite validar las respuestas con Pydantic.
- **Embeddings propios:** `gemini-embedding-001` permite construir el RAG con el mismo proveedor y una sola credencial.
- **Disponibilidad y costo:** tiene nivel gratuito, adecuado para un prototipo académico.
- **Latencia:** se usa un modelo de la familia Flash, orientado a respuestas rápidas, con razonamiento mínimo y límite de tokens de salida por agente.
- **Límites de uso:** el nivel gratuito es limitado (en el panel de AI Studio durante las pruebas se observaron cerca de 5 solicitudes por minuto y 20 por día para el modelo de texto; estos valores pueden cambiar). Por eso el sistema reduce llamadas (verificación determinista primero), reintenta ante errores 503/429 y cae a un **modo demo** cuando Gemini no está disponible.

No se combinaron modelos distintos: usar uno solo simplifica la arquitectura, las credenciales y la trazabilidad.

## 5. Agentes y orquestador

### Agentes

| Agente | Objetivo | Entradas | Herramientas / decisión | Salida |
|---|---|---|---|---|
| **Analista** | Interpretar la consulta y decidir si se puede planificar | Texto, imagen opcional, coordenadas opcionales | Decide si la consulta es suficiente, contradictoria o fuera de alcance, y **elige qué herramientas** se necesitan | JSON con tipo de consulta, intereses, presupuesto, tiempo, zona y su origen, preguntas de aclaración, contradicciones y herramientas elegidas |
| **Planificador** | Armar el itinerario usando solo evidencia | Diagnóstico, resultados de herramientas, fragmentos RAG y, si existen, observaciones del Verificador | Decide qué lugares incluir y su orden por cercanía; no puede inventar lugares | Recomendación, lugares sugeridos con fuente y tramos |
| **Verificador** | Revisar el plan sin generar otro | Diagnóstico, plan, evidencia y tramos | Aprueba o rechaza con observaciones. Primero corre **comprobaciones deterministas en Python**; solo llama al modelo si hay advertencias | `aprobado` y lista de `observaciones` |

Comprobaciones del Verificador: cada lugar está en la evidencia de las herramientas o del RAG; el tiempo total (visitas más tramos) no supera el disponible; no se afirman precios, horarios ni transporte público sin verificar; el nivel de costo es coherente con el presupuesto.

### Decisiones del orquestador

Cada decisión queda registrada en la traza con su motivo:

1. **Fuera de alcance:** detiene el flujo; no ejecuta herramientas ni planificador.
2. **Información insuficiente o contradictoria:** no arma itinerario; devuelve preguntas de aclaración.
3. **Información suficiente:** ejecuta las herramientas que eligió el Analista. Si `lugares` devuelve 0 resultados, **replanifica una sola vez** relajando los filtros.
4. **Verificador rechaza el plan:** el Planificador corrige **una sola vez**; si vuelve a fallar, el plan se entrega con advertencias, sin bucles.
5. **Gemini no disponible (503, 429 o sin clave):** pasa al **modo demo**, lo registra en la traza y muestra un aviso en la interfaz.
6. **Motor de ejecución:** registra al inicio si se usa Gemini o el modo demo.

## 6. Herramientas

| Herramienta | Función | Fuente |
|---|---|---|
| `lugares` | Consulta y filtra el dataset propio por intereses, localidad, nivel de costo, duración e ideal para | `backend/datos/lugares_bogota.csv` |
| `rag` | Recupera los 4 fragmentos más relevantes de guías y documentos indexados | Documentos propios y subidos |
| `geocodificar` | Convierte una zona o dirección en coordenadas. Primero busca en el dataset propio (centroide de la zona) y, si no hay coincidencia, consulta Nominatim | Dataset propio y OpenStreetMap/Nominatim |
| `ubicacion` | Geocodificación inversa de las coordenadas del usuario | OpenStreetMap/Nominatim |
| `ruta` | Distancia y duración a pie, en carro o en bicicleta entre paradas | OpenRouteService |
| `clima` | Clima de Bogotá para planes al aire libre | Open-Meteo |
| **`guardar_itinerario`** (acción) | Guarda el itinerario con id, fecha y hash SHA-256 | SQLite |

**Reglas de las herramientas externas**

- Nominatim: `User-Agent` propio, máximo 1 petición por segundo y caché en memoria.
- OpenRouteService: coordenadas en orden `[longitud, latitud]` y timeout de 10 segundos.
- Si ORS falla (clave ausente o inválida, URL obsoleta, límite excedido o timeout), el sistema **no se rompe**: devuelve una **estimación en línea recta (Haversine)**, claramente etiquetada como estimación, y registra el motivo en la traza.

**Acción con confirmación:** `POST /api/itinerarios/{id}` exige `"confirmado": true`; sin ese campo responde 400 y no guarda. Si el plan ya fue guardado responde 409 sin duplicar. En la interfaz, el botón abre un modal con lo que se va a guardar y pide confirmación.

## 7. Fuentes de conocimiento y datos propios

- `backend/datos/lugares_bogota.csv`: 38 lugares reales de Bogotá con categoría, localidad, barrio, coordenadas aproximadas, descripción, nivel de costo cualitativo, duración recomendada, ideal para y fuente. No incluye horarios ni precios exactos porque cambian.
- `backend/datos/guia_bogota.txt`: guía general (zonas, movilidad en general, clima, altura y avisos de verificación). Sin cifras de precios.
- **Documentos del usuario:** se pueden cargar PDF, TXT o CSV (máximo 5 MB). El texto se divide en fragmentos de unos 1.000 caracteres, se vectoriza con `gemini-embedding-001` y se guarda en SQLite. Las filas de un CSV se convierten en fragmentos legibles con el nombre del archivo y el número de fila.
- Al iniciar el backend, si hay `GEMINI_API_KEY`, se indexan automáticamente la guía y el CSV (una sola vez).

**RAG:** la técnica de recuperación es similitud coseno en memoria sobre los fragmentos almacenados, sin base vectorial dedicada, suficiente para el volumen del prototipo. Cada lugar sugerido muestra su fuente.

## 8. Estructura del repositorio

```
.
├── backend/
│   ├── main.py                 # API FastAPI: endpoints, validación, guardado
│   ├── orquestador.py          # Orquestación y decisiones del flujo
│   ├── agentes.py              # Analista, Planificador, Verificador y verificación determinista
│   ├── inteligencia.py         # Gemini, RAG, geocodificación, rutas y clima
│   ├── esquemas.py             # Modelos Pydantic compartidos
│   ├── almacen.py              # Persistencia SQLite
│   ├── datos/                  # lugares_bogota.csv y guia_bogota.txt
│   ├── tests/                  # Pruebas pytest, matriz y resultados
│   ├── probar_lugares.py       # Prueba rápida de la herramienta lugares
│   ├── probar_geo.py           # Prueba de geocodificación, rutas y fallback
│   ├── probar_orquestador.py   # Prueba del orquestador y del guardado
│   ├── probar_gemini_real.py   # Prueba manual con Gemini real (consume cuota)
│   ├── requirements.txt
│   ├── requirements-dev.txt    # pytest (solo desarrollo)
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── services/api.js
│   │   └── components/         # Formulario, resultado, traza, chat, historial
│   ├── .env.example
│   └── package.json
├── .gitignore
└── README.md
```

## 9. Instalación y ejecución

### Requisitos

- Python 3.11 o superior (probado en Windows con PowerShell)
- Node.js y npm
- Una clave de Gemini (Google AI Studio) y, opcionalmente, una clave de OpenRouteService

### Variables de entorno

Copia `backend/.env.example` a `backend/.env` y completa los valores. **Nunca subas el archivo `.env`.**

| Variable | Obligatoria | Descripción |
|---|---|---|
| `GEMINI_API_KEY` | Para usar Gemini | Sin ella la aplicación funciona en modo demo |
| `GEMINI_MODEL` | Con Gemini | Modelo de texto/imagen |
| `GEMINI_EMBEDDING_MODEL` | No | Por defecto `gemini-embedding-001` |
| `ORS_API_KEY` | No | Sin ella las rutas son estimaciones en línea recta |
| `ORS_BASE_URL` | No | Por defecto `https://api.heigit.org/openrouteservice` |
| `MAPAROLO_DB` | No | Ruta de la base SQLite (por defecto `backend/maparolo.sqlite3`) |

En el frontend, `VITE_API_URL` (opcional) define la URL del backend; por defecto `http://127.0.0.1:8000/api`.

### Backend

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # y completar las claves
.\venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000
```

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Abrir `http://localhost:5173`. El indicador de la barra superior muestra si Gemini está configurado o si se trabaja en modo demo.

### Modo demo

Sin `GEMINI_API_KEY`, el análisis funciona con un clasificador por palabras clave sobre el dataset propio. El chat y la indexación de documentos requieren Gemini.

## 10. API principal

| Método | Ruta | Función |
|---|---|---|
| GET | `/api/health` | Estado del servicio (`demo` o `gemini_configured`) |
| POST | `/api/analyze` | Analiza un plan enviado como JSON |
| POST | `/api/multimodal` | Analiza texto, imagen opcional y coordenadas opcionales (la usa la interfaz) |
| GET | `/api/reportes` | Historial de planes con su traza |
| POST | `/api/documentos` | Indexa un PDF, TXT o CSV para el RAG |
| POST | `/api/chat/{id}` | Pregunta de seguimiento sobre un plan |
| GET | `/api/chat/{id}` | Historial de la conversación de un plan |
| POST | `/api/itinerarios/{id}` | Guarda el itinerario (requiere `"confirmado": true`) |
| GET | `/api/itinerarios` | Lista los itinerarios guardados |
| GET | `/api/itinerarios/{id}` | Consulta un itinerario |

## 11. Chat contextual y memoria

Cada plan tiene un chat de seguimiento. Cada respuesta se genera con el historial reciente de la conversación (últimos 12 mensajes), los datos del plan, los resultados de las herramientas y los fragmentos recuperados por RAG. Lo que no está respaldado por las fuentes se marca como **no verificado**. Ambos mensajes (usuario y asistente) se guardan y se recuperan después de reiniciar la aplicación.

## 12. Trazabilidad y persistencia

Por cada procesamiento se guarda en SQLite una traza ordenada con: tipo de paso (agente, herramienta, decisión del orquestador o acción), nombre, entrada resumida, resultado resumido, estado (ok, estimado o error) y duración en milisegundos. En las llamadas a Gemini se registran modelo, duración, tokens y reintentos. **No se almacenan razonamientos internos del modelo**, solo resultados. La interfaz muestra esta traza en "Trazabilidad y fuentes", con las decisiones del orquestador resaltadas.

Casos, análisis, conversaciones e itinerarios se recuperan después de reiniciar el backend.

## 13. Seguridad y privacidad

- Las credenciales están solo en `.env`, excluido del repositorio junto con los archivos `.sqlite3`.
- Instrucciones anti-inyección de prompts: el texto del usuario, las imágenes y los documentos se tratan como datos, no como instrucciones.
- Límites de tamaño (5 MB) y tipo de archivo para imágenes y documentos; CORS restringido al frontend local.
- La interfaz pide no incluir datos personales ni información sensible. La ubicación es opcional.
- La acción que modifica registros exige confirmación explícita del usuario.
- Todas las respuestas incluyen el aviso de verificar horarios, precios y disponibilidad en canales oficiales.

## 14. Pruebas y resultados

Las pruebas se ejecutan desde `backend/`:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\venv\Scripts\python.exe -m pytest -v
```

**Resultado de la última ejecución: 34 pruebas pasadas, 0 falladas** (5 advertencias de deprecación de FastAPI/Starlette y httpx, no bloqueantes). La salida completa está en `backend/tests/resultados_pruebas.txt` y la matriz detallada (caso, entrada, resultado esperado, resultado obtenido y archivo) en `backend/tests/MATRIZ_PRUEBAS.md`.

Las pruebas **no llaman a servicios reales**: usan una base SQLite temporal y simulan (mocks) Gemini, Nominatim, OpenRouteService y Open-Meteo, sin consumir cuota.

| Archivo | Qué verifica |
|---|---|
| `test_respuestas.py` | Entrada válida (estructura y tipos del JSON), información insuficiente, información contradictoria, consulta fuera de alcance y entradas inválidas (descripción corta, imagen no permitida, archivo mayor a 5 MB) |
| `test_servicios_externos.py` | Fallos de ORS (timeout, errores HTTP, clave ausente), Nominatim caído, Open-Meteo caído y Gemini caído o sin clave, con su registro en la traza |
| `test_rag.py` | Carga de TXT y CSV, recuperación con fuente, rechazo de formatos no permitidos |
| `test_orquestador.py` | Decisiones del orquestador: detener fuera de alcance, preguntar si falta información, replanificar una vez, rechazo del Verificador con una sola corrección y ausencia de bucles |
| `test_acciones.py` | Guardado sin confirmación (400), con confirmación (id, fecha y hash), duplicado (409) y listado |
| `test_persistencia.py` | Recuperación de casos, chat e itinerarios después de reiniciar la aplicación |
| `test_chat.py` | Uso del historial, datos del caso y resultados de herramientas; guardado de ambos mensajes |
| `test_traza.py` | Agentes, herramientas y fuentes guardados por procesamiento, sin razonamientos internos |

### Pruebas manuales con servicios reales

- `probar_lugares.py`: la consulta con intereses válidos devuelve 6 resultados del dataset; una consulta sin coincidencias devuelve lista vacía con su motivo.
- `probar_geo.py` (con `ORS_API_KEY` configurada):

```
(a) Geocodificación de "Plaza de Bolívar":        estado ok · OpenStreetMap/Nominatim
(b) Ruta a pie Museo del Oro → Museo Botero:      estado ok · 0.81 km · 9.8 min · OpenRouteService
(c) Fallo simulado (clave inválida):              estado estimado · 0.59 km · 7.8 min ·
                                                  Haversine (estimación en línea recta, no ruta real)
    + "La Candelaria" resuelta con el dataset propio a 0.35 km de la Plaza de Bolívar
```

- `probar_orquestador.py`: fuera de alcance, información insuficiente, consulta válida, guardado sin confirmación (400), guardado confirmado con hash SHA-256 y segundo guardado (409).
- Prueba de extremo a extremo en la interfaz con Gemini y ORS reales: el plan de La Candelaria muestra los tres agentes, las herramientas, las decisiones del orquestador, el recorrido con la insignia "ruta real" y el guardado con confirmación.

## 15. Limitaciones conocidas

- El dataset propio tiene 38 lugares y coordenadas aproximadas; no incluye horarios ni precios exactos a propósito.
- El nivel gratuito de Gemini tiene límites bajos de solicitudes por minuto y por día; ante errores 503 o 429 el sistema reintenta y, si no se recupera, usa el modo demo.
- La similitud coseno en memoria no escala a muchos documentos; para un volumen mayor habría que usar una base vectorial.
- Las rutas cubren caminar, carro y bicicleta; no se calculan tiempos ni costos de transporte público.
- No hay autenticación de usuarios; es un prototipo académico.
- Las secciones "Mapa de lugares" y "Clima en Bogotá" del menú están marcadas como próximas; el clima ya se consulta como herramienta interna de los agentes.
- Los nombres internos de algunas tablas, campos y endpoints (`reportes`, `reporte`) provienen del proyecto base y se conservaron para no migrar la base de datos.
