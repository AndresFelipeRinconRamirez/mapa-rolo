export default function ResultadoAnalisis({ result }) {
  const analysis = result?.analysis;
  return (
    <div className={`panel result-panel ${result ? 'has-result' : ''}`}>
      <div className="result-top">
        <div>
          <div className="eyebrow muted">RESPUESTA DEL SISTEMA</div>
          <h3>{result ? 'Análisis generado' : 'Aquí aparecerá el resultado'}</h3>
        </div>
        {result && <span className="mode-pill">{result.mode === 'gemini' ? 'GEMINI' : 'DEMO'}</span>}
      </div>
      {analysis ? (
        <>
          <div className="result-category">
            <div className="category-icon">✳</div>
            <div><small>CATEGORÍA SUGERIDA</small><b>{analysis.category}</b></div>
            <span className={`priority p-${analysis.priority.toLowerCase()}`}>{analysis.priority}</span>
          </div>
          <div className="summary-box">
            <small>RESUMEN</small><p>{analysis.summary}</p>
          </div>
          <div className="recommend-box">
            <div><span>✓</span><b>Siguiente paso sugerido</b></div>
            <p>{analysis.recommendation}</p>
          </div>
          {analysis.needs_clarification && <div className="clarify-box">Falta información: {analysis.clarifying_question}</div>}
          {result.warning && <div className="clarify-box">{result.warning}</div>}
          <div className="human-note">Una persona debe revisar la sugerencia antes de tomar una decisión.</div>
        </>
      ) : (
        <div className="placeholder-result">
          <div className="placeholder-art">
            <div className="placeholder-ring r1" />
            <div className="placeholder-ring r2" />
            <span>✳</span>
          </div>
          <p>Recibirás una categoría, prioridad, resumen y recomendación. El reporte se guardará temporalmente en memoria.</p>
          <div className="placeholder-chips"><span>Categoría</span><span>Prioridad</span><span>Recomendación</span></div>
        </div>
      )}
    </div>
  );
}
