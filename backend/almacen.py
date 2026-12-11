import hashlib
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB = Path(__file__).parent / "maparolo.sqlite3"


def _ruta_db():
    """Permite aislar las pruebas con MAPAROLO_DB sin cambiar la base real."""

    configurada = (os.getenv("MAPAROLO_DB") or "").strip()
    return Path(configurada).expanduser() if configurada else DB


def conectar():
    ruta = _ruta_db()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    conexion = sqlite3.connect(ruta)
    conexion.row_factory = sqlite3.Row
    return conexion


def iniciar():
    with conectar() as conexion:
        conexion.executescript(
            """CREATE TABLE IF NOT EXISTS reportes(id INTEGER PRIMARY KEY, datos TEXT);
            CREATE TABLE IF NOT EXISTS fragmentos(id INTEGER PRIMARY KEY, fuente TEXT, texto TEXT, vector TEXT, modelo TEXT);
            CREATE TABLE IF NOT EXISTS mensajes(id INTEGER PRIMARY KEY, reporte INTEGER, rol TEXT, texto TEXT);
            CREATE TABLE IF NOT EXISTS itinerarios(
                id INTEGER PRIMARY KEY,
                reporte INTEGER UNIQUE,
                fecha TEXT DEFAULT CURRENT_TIMESTAMP,
                datos TEXT,
                hash TEXT
            );"""
        )
        columnas_itinerarios = [
            fila[1] for fila in conexion.execute("PRAGMA table_info(itinerarios)")
        ]
        if "datos" not in columnas_itinerarios:
            conexion.execute("ALTER TABLE itinerarios ADD COLUMN datos TEXT")
        if "hash" not in columnas_itinerarios:
            conexion.execute("ALTER TABLE itinerarios ADD COLUMN hash TEXT")

        # Migración simple desde la versión de soporte técnico.
        columnas = [fila[1] for fila in conexion.execute("PRAGMA table_info(tickets)")]
        if columnas:
            if "fecha" in columnas:
                conexion.execute(
                    "INSERT OR IGNORE INTO itinerarios(reporte,fecha) SELECT reporte,fecha FROM tickets"
                )
            else:
                conexion.execute(
                    "INSERT OR IGNORE INTO itinerarios(reporte) SELECT reporte FROM tickets"
                )
            conexion.execute("DROP TABLE tickets")
        # La guía de ejemplo del dominio anterior deja de estar disponible para el RAG.
        conexion.execute("DELETE FROM fragmentos WHERE fuente='conectividad.txt'")


def guardar(datos):
    with conectar() as conexion:
        return conexion.execute(
            "INSERT INTO reportes(datos) VALUES (?)",
            (json.dumps(datos, ensure_ascii=False),),
        ).lastrowid


def reportes():
    with conectar() as conexion:
        return [
            dict(json.loads(fila["datos"]), id=fila["id"])
            for fila in conexion.execute("SELECT * FROM reportes ORDER BY id DESC")
        ]


def reporte(id):
    return next((item for item in reportes() if item["id"] == id), None)


def actualizar_reporte(id, datos):
    with conectar() as conexion:
        conexion.execute(
            "UPDATE reportes SET datos=? WHERE id=?",
            (json.dumps(datos, ensure_ascii=False), id),
        )


def registrar_accion(reporte_id, paso):
    """Añade una acción confirmada a la traza persistida del reporte."""

    caso = reporte(reporte_id)
    if not caso:
        return None
    caso.pop("id", None)
    caso.setdefault("traza", []).append(paso)
    actualizar_reporte(reporte_id, caso)
    return paso


def _decodificar_itinerario(fila):
    datos = {}
    if fila["datos"]:
        try:
            datos = json.loads(fila["datos"])
        except (TypeError, ValueError):
            datos = {}
    return {
        "id": fila["id"],
        "reporte": fila["reporte"],
        "fecha": fila["fecha"],
        "nombre": datos.get("nombre") or f"Plan {fila['reporte']}",
        "lugares": datos.get("lugares") or [],
        "tramos": datos.get("tramos") or [],
        "hash": fila["hash"] or datos.get("hash") or "",
        "resumen_verificable": datos.get("resumen_verificable") or "",
    }


def crear_itinerario(caso):
    """Persiste el itinerario confirmado y devuelve su representación verificable."""

    analysis = caso.get("analysis") or {}
    lugares = analysis.get("lugares_sugeridos") or []
    tramos = analysis.get("tramos") or []
    reporte_id = caso.get("id")
    nombre = caso.get("subject") or analysis.get("resumen") or f"Plan {reporte_id}"

    contenido = {
        "reporte": reporte_id,
        "nombre": nombre,
        "lugares": lugares,
        "tramos": tramos,
    }
    canonico = json.dumps(
        contenido,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    huella = hashlib.sha256(canonico.encode("utf-8")).hexdigest()
    fecha = datetime.now(timezone.utc).isoformat(timespec="seconds")
    datos = {
        **contenido,
        "fecha": fecha,
        "hash": huella,
        "resumen_verificable": (
            f"Mapa Rolo | {len(lugares)} "
            f"{'lugar' if len(lugares) == 1 else 'lugares'} | {len(tramos)} "
            f"{'tramo' if len(tramos) == 1 else 'tramos'} | sha256:{huella[:16]}"
        ),
    }

    try:
        with conectar() as conexion:
            id_itinerario = conexion.execute(
                "INSERT INTO itinerarios(reporte,fecha,datos,hash) VALUES (?,?,?,?)",
                (
                    reporte_id,
                    fecha,
                    json.dumps(datos, ensure_ascii=False),
                    huella,
                ),
            ).lastrowid
    except sqlite3.IntegrityError:
        return None

    return {"id": id_itinerario, **datos}


def listar_itinerarios():
    with conectar() as conexion:
        return [
            _decodificar_itinerario(fila)
            for fila in conexion.execute("SELECT * FROM itinerarios ORDER BY id DESC")
        ]


def obtener_itinerario(id):
    with conectar() as conexion:
        fila = conexion.execute(
            "SELECT * FROM itinerarios WHERE id=?", (id,)
        ).fetchone()
    return _decodificar_itinerario(fila) if fila else None


def obtener_itinerario_por_reporte(reporte_id):
    with conectar() as conexion:
        fila = conexion.execute(
            "SELECT * FROM itinerarios WHERE reporte=?", (reporte_id,)
        ).fetchone()
    return _decodificar_itinerario(fila) if fila else None
