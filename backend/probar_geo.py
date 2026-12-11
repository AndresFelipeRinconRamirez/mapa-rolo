import os

from inteligencia import calcular_ruta, geocodificar_lugar

BOGOTA = {
    "lat_min": 4.0,
    "lat_max": 4.9,
    "lon_min": -74.3,
    "lon_max": -73.9,
}
MUSEO_DEL_ORO = (4.6019, -74.0721)
MUSEO_BOTERO = (4.5967, -74.0730)


def mostrar_geo(resultado):
    print("\n(a) Geocodificación de Plaza de Bolívar")
    print(f"  estado: {resultado.get('estado')}")
    print(f"  nombre: {resultado.get('nombre')}")
    print(f"  latitud: {resultado.get('latitud')}")
    print(f"  longitud: {resultado.get('longitud')}")
    print(f"  fuente: {resultado.get('fuente')}")
    if resultado.get("motivo"):
        print(f"  motivo: {resultado['motivo']}")


def mostrar_ruta(titulo, resultado):
    print(f"\n{titulo}")
    print(f"  estado: {resultado.get('estado')}")
    print(f"  distancia_km: {resultado.get('distancia_km')}")
    print(f"  duracion_min: {resultado.get('duracion_min')}")
    print(f"  perfil: {resultado.get('perfil')}")
    print(f"  fuente: {resultado.get('fuente')}")
    if resultado.get("motivo"):
        print(f"  motivo: {resultado['motivo']}")


def main():
    geo = geocodificar_lugar("Plaza de Bolívar")
    mostrar_geo(geo)
    if geo.get("estado") != "ok":
        raise SystemExit("Fallo: no se pudo geocodificar Plaza de Bolívar.")
    lat = float(geo["latitud"])
    lon = float(geo["longitud"])
    if not (
        BOGOTA["lat_min"] <= lat <= BOGOTA["lat_max"]
        and BOGOTA["lon_min"] <= lon <= BOGOTA["lon_max"]
    ):
        raise SystemExit("Fallo: las coordenadas no están dentro de Bogotá.")

    ruta = calcular_ruta(MUSEO_DEL_ORO, MUSEO_BOTERO, "foot-walking")
    mostrar_ruta("(b) Ruta a pie Museo del Oro -> Museo Botero", ruta)
    if os.getenv("ORS_API_KEY"):
        if ruta.get("estado") != "ok":
            raise SystemExit(
                f"Fallo: con ORS_API_KEY se esperaba una ruta real 'ok' y se obtuvo "
                f"'{ruta.get('estado')}'."
            )
        if ruta.get("fuente") != "OpenRouteService":
            raise SystemExit(
                f"Fallo: la ruta real debe venir de OpenRouteService y vino de "
                f"'{ruta.get('fuente')}'."
            )
        if not (ruta.get("distancia_km") or 0) > 0 or not (ruta.get("duracion_min") or 0) > 0:
            raise SystemExit("Fallo: la ruta real no devolvió distancia y duración positivas.")
    elif ruta.get("estado") != "estimado":
        raise SystemExit(
            f"Fallo: sin ORS_API_KEY se esperaba una estimación y se obtuvo "
            f"'{ruta.get('estado')}'."
        )

    clave_original = os.environ.get("ORS_API_KEY")
    os.environ["ORS_API_KEY"] = "clave-invalida-solo-para-prueba"
    try:
        fallo = calcular_ruta(MUSEO_DEL_ORO, MUSEO_BOTERO, "foot-walking")
    finally:
        if clave_original is None:
            os.environ.pop("ORS_API_KEY", None)
        else:
            os.environ["ORS_API_KEY"] = clave_original
    mostrar_ruta("(c) Simulación de fallo con clave inválida", fallo)
    if fallo.get("estado") != "estimado":
        raise SystemExit("Fallo: la clave inválida no produjo una estimación.")
    if "clave inválida o sin permiso" not in (fallo.get("motivo") or ""):
        raise SystemExit(
            f"Fallo: motivo inesperado para la clave inválida: "
            f"'{fallo.get('motivo')}'."
        )

    print("\nOK: geocodificación, ruta real y fallback por clave inválida pasaron.")


if __name__ == "__main__":
    main()
