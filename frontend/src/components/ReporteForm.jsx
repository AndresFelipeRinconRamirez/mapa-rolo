export default function ReporteForm({ setImagen, coords, onLocation, subject, description, setSubject, setDescription, onSubmit, loading, error, saved }) {
  return (<div className="panel form-panel plan-panel">
    <div className="panel-heading">
      <span className="step-pill">01</span>
      <div>
        <h3>Cuéntanos tu plan</h3>
        <p>Evita incluir datos personales o información sensible.</p>
      </div>
    </div>
    <form className="plan-form" onSubmit={onSubmit}>
      <label className="field">TÍTULO DEL PLAN
        <input required minLength="3" maxLength="120" disabled={loading || saved} value={subject} onChange={e => setSubject(e.target.value)} placeholder="Ej. Fin de semana gastronómico en La Candelaria" />
      </label>
      <label className="field">¿QUÉ QUIERES HACER EN BOGOTÁ?
        <textarea required minLength="8" maxLength="3000" rows="6" disabled={loading || saved} value={description} onChange={e => setDescription(e.target.value)} placeholder="Cuéntanos tus intereses, presupuesto aproximado (ej. $ 20.000 COP), tiempo disponible, zona preferida y cuántas personas viajan…" />
      </label>
      <div className="form-tools">
        <label className="field file-field">IMAGEN OPCIONAL (LUGAR O FOLLETO)
          <input type="file" accept="image/png,image/jpeg,image/webp" disabled={loading || saved} onChange={e => setImagen(e.target.files[0])} />
        </label>
        <button type="button" className="outline-btn" disabled={loading || saved} onClick={onLocation}>{coords ? 'Ubicación capturada' : 'Usar mi ubicación (opcional)'}</button>
      </div>
      <div className="form-hint">
        <span>⌁</span> La calidad del plan depende de los detalles que describas.
      </div>
      <button className="primary-btn submit-btn" disabled={loading || saved}>{loading ? 'Analizando…' : saved ? 'Plan creado' : 'Crear plan'} <span>→</span>
      </button>
      {error && <div className="error-box">{error}</div>}
    </form>
  </div>);
}
