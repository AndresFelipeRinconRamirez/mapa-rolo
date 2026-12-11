import math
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
PLAZA_BOLIVAR = (4.598, -74.076)


def distancia_km(punto_a, punto_b):
    lat1, lon1 = map(math.radians, punto_a)
    lat2, lon2 = map(math.radians, punto_b)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    )
    return 6371.0088 * 2 * math.asin(math.sqrt(a))


def mostrar_geo(resultado, titulo="(a) Geocodificación de Plaza de Bolívar"):
    print(f"\n{titulo}")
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

    candelaria = geocodificar_lugar("La Candelaria")
    mostrar_geo(candelaria, "(a2) Geocodificación local de La Candelaria")
    if candelaria.get("estado") != "ok":
        raise SystemExit("Fallo: no se pudo geocodificar La Candelaria.")
    distancia = distancia_km(
        (float(candelaria["latitud"]), float(candelaria["longitud"])),
        PLAZA_BOLIVAR,
    )
    print(f"  distancia a Plaza de Bolívar: {distancia:.2f} km")
    if distancia > 1.5:
        raise SystemExit("Fallo: La Candelaria quedó a más de 1,5 km de Plaza de Bolívar.")
    if candelaria.get("fuente") != "Dataset propio Mapa Rolo (centroide de zona)":
        raise SystemExit("Fallo: La Candelaria no usó el centroide del dataset propio.")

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
