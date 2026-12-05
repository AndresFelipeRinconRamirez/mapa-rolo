import os, json, math, io, urllib.request, urllib.parse
from google import genai
from google.genai import types
from pypdf import PdfReader
from almacen import conectar

def cliente():
    return genai.Client(api_key=os.environ['GEMINI_API_KEY'])
def generar(instruccion, datos, esquema=None, imagen=None):
    partes=[types.Part.from_text(text=json.dumps(datos,ensure_ascii=False))]
    if imagen: partes.append(types.Part.from_bytes(data=imagen[0],mime_type=imagen[1]))
    config=types.GenerateContentConfig(system_instruction=instruccion, response_mime_type='application/json' if esquema else 'text/plain',response_schema=esquema)
    with cliente() as c:
        r=c.models.generate_content(
            model=os.environ['GEMINI_MODEL'],
            contents=partes,
            config=config)
    return json.loads(r.text) if esquema else r.text

def embedding(texto, tarea):
    with cliente() as c:
        r=c.models.embed_content(
            model=os.getenv(
                'GEMINI_EMBEDDING_MODEL',
                'gemini-embedding-001'),
            contents=texto,
            config=types.EmbedContentConfig(
                task_type=tarea))
    return r.embeddings[0].values

def indexar(nombre, contenido):
    texto='\n'.join(p.extract_text() or '' for p in PdfReader(io.BytesIO(contenido)).pages) if nombre.lower().endswith('.pdf') else contenido.decode('utf-8')
    texto=' '.join(texto.split())
    if not texto: raise ValueError('Documento sin texto extraíble')
    if len(texto)>60000: raise ValueError('Máximo 60000 caracteres extraídos')
    trozos=[texto[i:i+1000] for i in range(0,len(texto),850)]
    modelo=os.getenv('GEMINI_EMBEDDING_MODEL','gemini-embedding-001')
    filas=[(nombre,t,json.dumps(embedding(t,'RETRIEVAL_DOCUMENT')),modelo) for t in trozos]
    with conectar() as c:
        c.execute('DELETE FROM fragmentos WHERE fuente=?',(nombre,))
        c.executemany('INSERT INTO fragmentos(fuente,texto,vector,modelo) VALUES (?,?,?,?)',filas)
    return len(filas)
def recuperar(consulta):
    with conectar() as c: filas=list(c.execute('SELECT * FROM fragmentos WHERE modelo=?',(os.getenv('GEMINI_EMBEDDING_MODEL','gemini-embedding-001'),)))
    if not filas: return []
    q=embedding(consulta,'RETRIEVAL_QUERY')
    def similitud(v):
        return sum(a*b for a,b in zip(q,v))/(math.sqrt(sum(a*a for a in q))*math.sqrt(sum(b*b for b in v)) or 1)
    resultados=[dict(id=r['id'],fuente=r['fuente'],texto=r['texto'],similitud=similitud(json.loads(r['vector']))) for r in filas]
    return sorted(resultados,key=lambda r:r['similitud'],reverse=True)[:4]
def estado_externo():
    with urllib.request.urlopen('https://www.cloudflarestatus.com/api/v2/status.json',timeout=8) as r: return json.load(r)['status']
def ubicacion(lat,lon):
    url='https://nominatim.openstreetmap.org/reverse?'+urllib.parse.urlencode(dict(lat=lat,lon=lon,format='jsonv2'))
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Nexo-Educativo/1.0'}),timeout=8) as r: return json.load(r).get('display_name','No disponible')
