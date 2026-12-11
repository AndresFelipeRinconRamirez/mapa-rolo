export default function Sidebar({ mode, view, onReport, onHistory }) {
  const estado = mode === 'gemini' || mode === 'gemini_configured'
    ? 'Gemini configurado'
    : mode === 'demo'
      ? 'Modo demo'
      : mode === 'sin conexión'
        ? 'Sin conexión'
        : 'Conectando';
  const punto = mode === 'gemini' || mode === 'gemini_configured'
    ? 'dot-green'
    : mode === 'demo'
      ? 'dot-amber'
      : mode === 'sin conexión'
        ? 'dot-red'
        : 'dot-muted';

  return (<header className="topnav">
    <div className="topnav-inner">
      <div className="brand">
        <span className="brand-mark">M</span>
        <div>
          <b>MAPA ROLO</b>
          <small>Bogotá · planificador</small>
        </div>
      </div>
      <nav className="topnav-links" aria-label="Navegación principal">
        <button type="button" className={`topnav-link ${view === 'report' ? 'selected' : ''}`} onClick={onReport}>
          Planificar experiencia
        </button>
        <span className="topnav-link disabled" aria-disabled="true">
          Mapa de lugares <em className="badge-proxima">Próxima</em>
        </span>
        <span className="topnav-link disabled" aria-disabled="true">
          Clima en Bogotá <em className="badge-proxima">Próxima</em>
        </span>
        <button type="button" className={`topnav-link ${view === 'history' ? 'selected' : ''}`} onClick={onHistory}>
          Historial de planes
        </button>
      </nav>
      <div className="service-chip" title="Estado del servicio">
        <i className={`dot ${punto}`} />
        <span>{estado}</span>
      </div>
    </div>
  </header>);
}
