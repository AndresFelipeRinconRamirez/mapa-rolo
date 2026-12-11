from inteligencia import consultar_lugares


def mostrar(titulo, resultados):
    print(f"\n{titulo}: {len(resultados)} resultado(s)")
    for lugar in resultados:
        print(
            "  - "
            f"{lugar['nombre']} | {lugar['categoria']} | {lugar['localidad']} | "
            f"{lugar['nivel_costo']} | {lugar['duracion']} h | {lugar['fuente']}"
        )
    motivo = getattr(resultados, "motivo", "")
    if motivo:
        print(f"  Motivo: {motivo}")


def main():
    intereses = consultar_lugares(["museo", "historia"], nivel_costo_max="bajo")
    mostrar("Consulta con intereses válidos", intereses)
    if len(intereses) < 2:
        raise SystemExit("Fallo: se esperaban al menos 2 resultados para museo/historia con costo bajo.")

    inexistente = consultar_lugares(["xyz inexistente"])
    mostrar("Consulta sin coincidencias", inexistente)
    if inexistente:
        raise SystemExit("Fallo: se esperaba una lista vacía para un interés inexistente.")

    print("\nOK: las dos pruebas pasaron.")


if __name__ == "__main__":
    main()
