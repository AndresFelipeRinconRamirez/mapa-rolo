# Matriz de pruebas — Mapa Rolo

Fecha de ejecución: 2026-12-11  
Comando: `.\venv\Scripts\python.exe -m pytest -v`  
Resultado general: **34 passed, 0 failed, 5 warnings** (pytest 8.4.2, Python 3.15.2).
Salida completa: [`resultados_pruebas.txt`](./resultados_pruebas.txt)

Las pruebas usan una base temporal mediante `MAPAROLO_DB` y no llaman a Gemini, Nominatim ni ORS reales: por defecto trabajan en modo demo y los servicios externos están simulados con `monkeypatch`.

| # | Caso de prueba | Entrada | Resultado esperado | Resultado obtenido | Archivo del test |
|---|---|---|---|---|---|
| 1 | Guardado sin confirmación | Reporte válido; `POST /api/itinerarios/{id}` sin cuerpo y con `confirmado:false` | `400`, sin fila en `itinerarios` | OK | `backend/tests/test_acciones.py::test_guardado_requiere_confirmacion_explicita` |
| 2 | Guardado confirmado, hash, listado y duplicado | Reporte válido; `confirmado:true`; segundo intento | `200` con id/fecha/hash; hash reproduce el contenido; `GET` lista; segundo intento `409` | OK | `backend/tests/test_acciones.py::test_guardado_confirmado_hash_listado_y_duplicado` |
| 3 | Chat con contexto y persistencia | Reporte válido; dos preguntas; `generar` y `recuperar` simulados | Recibe caso, historial y fuentes; marca “no verificado”; guarda 4 mensajes | OK | `backend/tests/test_chat.py::test_chat_recibe_contexto_marca_no_verificado_y_guarda_ambos_mensajes` |
| 4 | Detener por fuera de alcance | Consulta sobre servidores y bases de datos | `fuera_de_alcance=true`; sin herramientas ni Planificador | OK | `backend/tests/test_orquestador.py::test_fuera_de_alcance_detiene_el_flujo` |
| 5 | Detener por falta de información | “Quiero un plan” | Preguntas de aclaración; sin lugares ni tramos | OK | `backend/tests/test_orquestador.py::test_falta_de_informacion_detiene_antes_de_planificar` |
| 6 | Replanificación única de lugares | `consultar_lugares` devuelve 0 y luego un lugar | Dos llamadas exactas; decisión de replanificación y plan generado | OK | `backend/tests/test_orquestador.py::test_replanifica_una_sola_vez_si_lugares_devuelve_cero` |
| 7 | Rechazo del Verificador y una sola corrección | Verificador siempre rechaza | Exactamente 2 intentos; advertencias; sin bucle infinito | OK | `backend/tests/test_orquestador.py::test_verificador_rechaza_y_solo_hay_una_correccion` |
| 8 | Persistencia tras reiniciar | Caso + chat (2 mensajes) + itinerario; recargar app con la misma base | `GET /api/reportes`, historial de chat e itinerarios conservan los datos | OK | `backend/tests/test_persistencia.py::test_historial_sobrevive_al_reinicio_de_la_aplicacion` |
| 9 | Indexación TXT y CSV | Dos archivos pequeños; embeddings simulados | Fragmentos indexados; `recuperar()` devuelve fuentes | OK | `backend/tests/test_rag.py::test_txt_y_csv_se_indexan_y_recuperan` |
| 10 | Chat cita fuente RAG | Pregunta sobre documento indexado; `generar` simulado | Respuesta y contexto citan `guia_bogota.txt` | OK | `backend/tests/test_rag.py::test_el_chat_cita_la_fuente_recuperada` |
| 11 | Formato no permitido | Archivo `.exe` | `400` y sin indexar | OK | `backend/tests/test_rag.py::test_formato_no_permitido_se_rechaza` |
| 12 | Respuesta válida completa | Consulta con intereses, presupuesto, tiempo y zona | Todos los campos del esquema; tipos válidos; plan y verificación aprobada | OK | `backend/tests/test_respuestas.py::test_entrada_valida_cumple_esquema` |
| 13 | Información insuficiente | Consulta sin datos suficientes | `informacion_suficiente=false`, preguntas no vacías, sin plan | OK | `backend/tests/test_respuestas.py::test_informacion_insuficiente_pregunta_y_no_planifica` |
| 14 | Información contradictoria | Presupuesto económico y expectativa de lujo | `contradicciones` no vacías; sin plan | OK | `backend/tests/test_respuestas.py::test_informacion_contradictoria_pregunta_y_no_planifica` |
| 15 | Fuera de alcance | Consulta de soporte técnico | `fuera_de_alcance=true`; fuentes vacías; sin herramientas | OK | `backend/tests/test_respuestas.py::test_fuera_de_alcance_no_ejecuta_herramientas` |
| 16 | Entradas inválidas | Descripción corta, imagen `image/gif`, archivo de más de 5 MB | Errores 4xx controlados | OK | `backend/tests/test_respuestas.py::test_entradas_invalidas_devuelven_4xx_controlado` |
| 17 | ORS HTTP 400 | `_solicitar_ors` lanza HTTP 400 | Estado `estimado`, sin excepción | OK | `backend/tests/test_servicios_externos.py::test_ors_errores_http_se_convierten_en_estimacion[400]` |
| 18 | ORS HTTP 401 | `_solicitar_ors` lanza HTTP 401 | `clave inválida o sin permiso`; estado `estimado` | OK | `backend/tests/test_servicios_externos.py::test_ors_errores_http_se_convierten_en_estimacion[401]` |
| 19 | ORS HTTP 403 | `_solicitar_ors` lanza HTTP 403 | `clave inválida o sin permiso`; estado `estimado` | OK | `backend/tests/test_servicios_externos.py::test_ors_errores_http_se_convierten_en_estimacion[403]` |
| 20 | ORS HTTP 404 | `_solicitar_ors` lanza HTTP 404 | Estado `estimado`, sin excepción | OK | `backend/tests/test_servicios_externos.py::test_ors_errores_http_se_convierten_en_estimacion[404]` |
| 21 | ORS HTTP 410 | `_solicitar_ors` lanza HTTP 410 | `URL del servicio obsoleta`; estado `estimado` | OK | `backend/tests/test_servicios_externos.py::test_ors_errores_http_se_convierten_en_estimacion[410]` |
| 22 | ORS HTTP 429 | `_solicitar_ors` lanza HTTP 429 | `límite de cuota excedido`; estado `estimado` | OK | `backend/tests/test_servicios_externos.py::test_ors_errores_http_se_convierten_en_estimacion[429]` |
| 23 | ORS HTTP 500 | `_solicitar_ors` lanza HTTP 500 | Estado `estimado`, sin excepción | OK | `backend/tests/test_servicios_externos.py::test_ors_errores_http_se_convierten_en_estimacion[500]` |
| 24 | ORS timeout | `TimeoutError` | `tiempo agotado`; Haversine | OK | `backend/tests/test_servicios_externos.py::test_ors_timeout_se_convierte_en_estimacion[error0]` |
| 25 | ORS timeout envuelto | `URLError(TimeoutError)` | `tiempo agotado`; Haversine | OK | `backend/tests/test_servicios_externos.py::test_ors_timeout_se_convierte_en_estimacion[error1]` |
| 26 | ORS sin clave | `ORS_API_KEY` ausente | Estado `estimado`; motivo de clave no configurada | OK | `backend/tests/test_servicios_externos.py::test_ors_sin_clave_usa_haversine_sin_excepcion` |
| 27 | Matriz ORS 5xx | `calcular_distancias` con HTTP 503 | Estimación Haversine, sin excepción | OK | `backend/tests/test_servicios_externos.py::test_ors_5xx_tambien_afecta_a_matriz` |
| 28 | Nominatim caído | Error de conexión al geocodificar | `geocodificar` en estado `error`; el flujo genera plan | OK | `backend/tests/test_servicios_externos.py::test_nominatim_caido_el_flujo_continua` |
| 29 | Open-Meteo caído | Error al consultar clima | Plan generado sin clima; traza registra el error | OK | `backend/tests/test_servicios_externos.py::test_open_meteo_caido_genera_plan_sin_clima` |
| 30 | Sin Gemini | `GEMINI_API_KEY` vacía | Modo demo; decisión `seleccionar_motor` registrada | OK | `backend/tests/test_servicios_externos.py::test_sin_gemini_usa_demo_y_lo_registra` |
| 31 | Gemini caído | Clave simulada y `generar` lanza excepción | Fallback a demo; decisión `fallback_modo_demo` registrada | OK | `backend/tests/test_servicios_externos.py::test_gemini_caido_hace_fallback_y_lo_registra` |
| 32 | Traza persistida y sin razonamiento interno | Dos consultas (válida y fuera de alcance) | `GET /api/reportes` devuelve agentes, herramientas, fuentes, estado y duración; sin cadenas internas | OK | `backend/tests/test_traza.py::test_traza_persistida_de_cada_procesamiento` |
| 33 | Geocodificación local sin Nominatim | “La Candelaria” y `_solicitar_nominatim` simulado para fallar | Centroide del dataset propio; 0,35 km de la Plaza de Bolívar; sin red | OK | `backend/tests/test_servicios_externos.py::test_geocodificar_zona_conocida_no_usa_nominatim` |
| 34 | Verificación determinista sin Gemini | Plan válido con evidencia; `generar` simulado para fallar si se invoca | Verificación aprobada por reglas; traza `verificacion_determinista`; cero llamadas a Gemini | OK | `backend/tests/test_orquestador.py::test_verificacion_determinista_aprobada_no_llama_a_gemini` |

## Ejecución

```powershell
cd backend
.\venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\venv\Scripts\python.exe -m pytest -v
```

La base de pruebas se aísla con `MAPAROLO_DB`; si la variable no se define, la aplicación usa `backend/maparolo.sqlite3`. Las pruebas configuran una ruta temporal y nunca abren la base real.

## Prueba manual con servicios reales

```powershell
cd backend
.\venv\Scripts\python.exe probar_gemini_real.py
```

Este script solo ejecuta las cuatro consultas si existe `GEMINI_API_KEY`. No forma parte de pytest.
