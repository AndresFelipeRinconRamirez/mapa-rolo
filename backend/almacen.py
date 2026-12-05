import sqlite3, json
from pathlib import Path
DB = Path(__file__).parent / 'nexo.sqlite3'
def conectar():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c
def iniciar():
    with conectar() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS reportes(id INTEGER PRIMARY KEY, datos TEXT);
        CREATE TABLE IF NOT EXISTS fragmentos(id INTEGER PRIMARY KEY, fuente TEXT, texto TEXT, vector TEXT, modelo TEXT);
        CREATE TABLE IF NOT EXISTS mensajes(id INTEGER PRIMARY KEY, reporte INTEGER, rol TEXT, texto TEXT);
        CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY, reporte INTEGER UNIQUE, fecha TEXT DEFAULT CURRENT_TIMESTAMP);''')
def guardar(datos):
    with conectar() as c:
        return c.execute('INSERT INTO reportes(datos) VALUES (?)',(json.dumps(datos,ensure_ascii=False),)).lastrowid
def reportes():
    with conectar() as c:
        return [dict(json.loads(r['datos']),id=r['id']) for r in c.execute('SELECT * FROM reportes ORDER BY id DESC')]
def reporte(id):
    return next((r for r in reportes() if r['id']==id),None)
