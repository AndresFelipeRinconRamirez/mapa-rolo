export default function Sidebar({ mode, view, onReport, onHistory }) {
  return (<aside className="sidebar">
    <div className="brand">
      <span className="brand-mark">N</span>
      <div>
        <b>NEXO</b>
        <small>AI SERVICE DESK</small>
      </div>
    </div>
    <div className="side-label">ESPACIO DE TRABAJO</div>
    <button type="button" className={`nav-item ${view === "report" ? "selected" : ""}`} onClick={onReport}>
      <span>✳</span> Análisis de reporte</button>
    <div className="nav-item disabled">
      <span>⌖</span> Ubicación <em>PRÓXIMA</em>
    </div>
    <div className="nav-item disabled">
      <span>▤</span> Guías y fuentes <em>PRÓXIMA</em>
    </div>
    <button type="button" className={`nav-item ${view === "history" ? "selected" : ""}`} onClick={onHistory}>
      <span>◷</span> Historial</button>
    <div className="sidebar-bottom">
      <div className="side-label">ESTADO DEL SERVICIO</div>
      <div className="status-card">
        <i className={mode === 'sin conexión' ? 'red-dot' : 'green-dot'}/>
        <div>
          <b>{mode === 'gemini' ? 'Gemini activo' : mode === 'gemini_configured' ? 'Gemini configurado' : mode === 'demo' ? 'Modo de demostración' : mode}</b>
          <small>API local · FastAPI</small>
        </div>
      </div>
      <div className="privacy-mini">Las recomendaciones son orientativas y requieren revisión humana.</div>
    </div>
    </aside>
  );
}
