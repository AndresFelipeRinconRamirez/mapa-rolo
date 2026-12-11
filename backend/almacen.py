import sqlite3, json
from pathlib import Path
DB = Path(__file__).parent / 'maparolo.sqlite3'
def conectar():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c
def iniciar():
    with conectar() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS reportes(id INTEGER PRIMARY KEY, datos TEXT);
        CREATE TABLE IF NOT EXISTS fragmentos(id INTEGER PRIMARY KEY, fuente TEXT, texto TEXT, vector TEXT, modelo TEXT);
        CREATE TABLE IF NOT EXISTS mensajes(id INTEGER PRIMARY KEY, reporte INTEGER, rol TEXT, texto TEXT);
        CREATE TABLE IF NOT EXISTS itinerarios(id INTEGER PRIMARY KEY, reporte INTEGER UNIQUE, fecha TEXT DEFAULT CURRENT_TIMESTAMP);''')
        # Migración simple desde la versión de soporte técnico.
        columnas = [fila[1] for fila in c.execute('PRAGMA table_info(tickets)')]
        if columnas:
            if 'fecha' in columnas:
                c.execute('INSERT OR IGNORE INTO itinerarios(reporte,fecha) SELECT reporte,fecha FROM tickets')
            else:
                c.execute('INSERT OR IGNORE INTO itinerarios(reporte) SELECT reporte FROM tickets')
            c.execute('DROP TABLE tickets')
        # La guía de ejemplo del dominio anterior deja de estar disponible para el RAG.
        c.execute("DELETE FROM fragmentos WHERE fuente='conectividad.txt'")
def guardar(datos):
    with conectar() as c:
        return c.execute('INSERT INTO reportes(datos) VALUES (?)',(json.dumps(datos,ensure_ascii=False),)).lastrowid
def reportes():
    with conectar() as c:
        return [dict(json.loads(r['datos']),id=r['id']) for r in c.execute('SELECT * FROM reportes ORDER BY id DESC')]
def reporte(id):
    return next((r for r in reportes() if r['id']==id),None)
