import ResultadoAnalisis from './ResultadoAnalisis';
export default function Historial({ reportes, loading, error, onRefresh }) {
    return (<section className="panel history-panel">
      <div className="section-head">
        <div><h2>Historial de reportes</h2><p>Registros temporales del servidor. Se pierden al reiniciarlo.</p></div>
        <button className="outline-btn" onClick={onRefresh} disabled={loading}>Actualizar</button>
      </div>
      {error && <p className="error-box">{error}</p>}
      {loading ? <p>Cargando historial…</p> : reportes.length === 0 ? <p>No hay reportes registrados.</p> : ([...reportes].reverse().map(reporte => (<details className="history-entry" key={reporte.id}>
            <summary>#{reporte.id} · {reporte.subject} · {reporte.analysis.priority}</summary>
            <p>{reporte.description}</p>
            <ResultadoAnalisis result={reporte}/>
          </details>)))}
    </section>);
}
