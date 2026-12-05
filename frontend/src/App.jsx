import { Documentos, Seguimiento } from './components/Capacidades';
import { useEffect, useState } from 'react';
import Sidebar from './components/Sidebar';
import Header from './components/Header';
import Hero from './components/Hero';
import ReporteForm from './components/ReporteForm';
import ResultadoAnalisis from './components/ResultadoAnalisis';
import Historial from './components/Historial';
import Footer from './components/Footer';
import { consultarEstado, analizarMultimodal, consultarReportes } from './services/api';
export default function App() {
    const [imagen,setImagen]=useState(null);
    const [coords,setCoords]=useState(null);
    const [subject, setSubject] = useState('');
    const [description, setDescription] = useState('');
    const [result, setResult] = useState(null);
    const [mode, setMode] = useState('conectando');
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');
    const [view, setView] = useState('report');
    const [reportes, setReportes] = useState([]);
    const [historyLoading, setHistoryLoading] = useState(false);
    const [historyError, setHistoryError] = useState('');
    useEffect(() => {
        consultarEstado().then(data => setMode(data.ai_mode))
            .catch(() => setMode('sin conexión'));
    }, []);
    // El servidor analiza y guarda el reporte en memoria.
    async function submit(event) {
        event.preventDefault();
        if (loading || result)
            return;
        setLoading(true);
        setError('');
        try {
            const f=new FormData(); f.append('subject',subject); f.append('description',description); if(imagen)f.append('imagen',imagen); if(coords){f.append('lat',coords.latitude);f.append('lon',coords.longitude);} const data=await analizarMultimodal(f);
            setResult(data);
            setMode(data.mode);
        }
        catch (err) {
            setError(err.message === 'Failed to fetch' ? 'No hay conexión con FastAPI.' : err.message);
        }
        finally {
            setLoading(false);
        }
    }
    function nuevoReporte() {
        if (loading)
            return;
        setImagen(null);setCoords(null);setSubject('');
        setDescription('');
        setResult(null);
        setError('');
        setView('report');
    }
    // Consultar el historial no consume cuota de Gemini.
    async function abrirHistorial() {
        setView('history');
        setHistoryLoading(true);
        setHistoryError('');
        try {
            setReportes(await consultarReportes());
        }
        catch (err) {
            setHistoryError(err.message);
        }
        finally {
            setHistoryLoading(false);
        }
    }
    return (<div className="app-shell">
      <Sidebar mode={mode} view={view} onReport={() => setView('report')} onHistory={abrirHistorial}/>
      <main className="main-area">
        <Header />
        <div className="page-wrap">
          <Hero />
          <Documentos />
          {view === 'report' ? (<>
              <section className="section-head">
                <div>
                  <div className="eyebrow muted">PRIMER FLUJO FUNCIONAL</div>
                  <h2>Analiza un reporte</h2>
                  <p>El análisis se registra en SQLite.</p>
                </div>
                <button className="outline-btn" type="button" onClick={nuevoReporte} disabled={loading}>Nuevo reporte</button>
              </section>
              <section className="work-grid">
                <ReporteForm key={result?.id || "nuevo"} setImagen={setImagen} coords={coords} onLocation={()=>navigator.geolocation.getCurrentPosition(p=>setCoords(p.coords),e=>setError(e.message))} subject={subject} description={description} setSubject={setSubject} setDescription={setDescription} onSubmit={submit} loading={loading} error={error} saved={Boolean(result)}/>
                <ResultadoAnalisis result={result}/>
              </section>
              <Seguimiento key={result?.id} result={result}/>
            </>) : <Historial reportes={reportes} loading={historyLoading} error={historyError} onRefresh={abrirHistorial}/>}
          <Footer />
        </div>
      </main>
    </div>);
}
