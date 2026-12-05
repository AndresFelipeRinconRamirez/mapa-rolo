export default function ReporteForm({ setImagen, coords, onLocation, subject, description, setSubject, setDescription, onSubmit, loading, error, saved }) {
  return (<div className="panel form-panel">
    <div className="panel-heading">
      <span className="step-pill">01</span>
      <div>
        <h3>Describe el caso</h3>
        <p>Evita incluir contraseñas o datos personales.</p>
      </div>
    </div>
    <form onSubmit={onSubmit}>
      <label>ASUNTO<input required minLength="3" maxLength="120" disabled={loading || saved} value={subject} onChange={e => setSubject(e.target.value)} placeholder="Ej. Conexión intermitente en el laboratorio"/>
      </label>
      <label>¿QUÉ ESTÁ OCURRIENDO?<textarea required minLength="8" maxLength="3000" rows="6" disabled={loading || saved} value={description} onChange={e => setDescription(e.target.value)} placeholder="Cuenta qué intentabas hacer, cuándo empezó y qué observaste…"/>
        </label>
        <label>IMAGEN OPCIONAL<input type="file" accept="image/png,image/jpeg,image/webp" disabled={loading||saved} onChange={e=>setImagen(e.target.files[0])}/></label><button type="button" className="outline-btn" disabled={loading||saved} onClick={onLocation}>{coords ? "Ubicación capturada" : "Compartir ubicación (opcional)"}</button><div className="form-hint">
          <span>⌁</span> La calidad de la recomendación depende de los detalles del reporte.</div>
        <button className="primary-btn submit-btn" disabled={loading || saved}>{loading ? 'Analizando…' : saved ? 'Reporte guardado' : 'Analizar reporte'} <span>→</span>
        </button>{error && <div className="error-box">{error}</div>}</form>
    </div>
  );
}
