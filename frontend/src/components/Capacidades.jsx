import { useState } from 'react';
import { cargarDocumento, guardarItinerario, conversar } from '../services/api';

export function Documentos() {
  const [archivo, A] = useState(null), [estado, E] = useState(''), [busy, B] = useState(false);
  return <section className="panel source-panel">
    <div className="source-copy">
      <h3>Guías y fuentes · RAG</h3>
      <p>Sube guías, folletos o documentos de Bogotá en PDF, TXT o CSV para que el planificador los consulte.</p>
    </div>
    <div className="source-actions">
      <input type="file" accept=".pdf,.txt,.csv" onChange={e => A(e.target.files[0])} />
      <button type="button" className="outline-btn" disabled={!archivo || busy} onClick={async () => {
        B(true);
        try {
          const r = await cargarDocumento(archivo);
          E(`${r.fuente}: ${r.fragmentos} fragmentos vectorizados`);
        } catch (e) {
          E(e.message);
        } finally {
          B(false);
        }
      }}>Indexar guía</button>
    </div>
    <p className="source-status">{estado}</p>
  </section>;
}

export function Seguimiento({ result }) {
  const [texto, T] = useState(''), [mensajes, M] = useState([]), [estado, E] = useState(''), [busy, B] = useState(false);
  if (!result) return null;
  return <section className="panel form-panel followup-panel">
    <div className="panel-heading">
      <span className="step-pill">02</span>
      <div>
        <h3>Plan {result.id}: seguimiento</h3>
        <p>Revisa la trazabilidad, guarda el itinerario o pregunta sobre tu plan.</p>
      </div>
    </div>
    <details className="trace-box">
      <summary>Trazabilidad y fuentes</summary>
      <pre>{JSON.stringify(result.traza, null, 2)}</pre>
    </details>
    {!result.analysis?.fuera_de_alcance && <button type="button" className="outline-btn" onClick={async () => {
      if (confirm(`¿Guardar este itinerario para el plan ${result.id}?`)) {
        try {
          const r = await guardarItinerario(result.id);
          E(`Itinerario ${r.id} guardado`);
        } catch (e) {
          E(e.message);
        }
      }
    }}>Guardar itinerario</button>}
    <p className="form-note">{estado}</p>
    <h3 className="chat-title">Pregunta sobre tu plan</h3>
    <div className="chat-log">
      {mensajes.map((m, i) => <p className="chat-message" key={i}><b>{m.rol}:</b> {m.texto}</p>)}
    </div>
    <form className="chat-form" onSubmit={async e => {
      e.preventDefault();
      B(true);
      try {
        const r = await conversar(result.id, texto);
        M([...mensajes, { rol: 'Tú', texto }, { rol: 'Mapa Rolo', texto: r.respuesta }]);
        T('');
      } catch (e) {
        E(e.message);
      } finally {
        B(false);
      }
    }}>
      <input required value={texto} onChange={e => T(e.target.value)} placeholder="Ej. ¿Qué puedo hacer si llueve?" />
      <button className="primary-btn" disabled={busy}>Consultar</button>
    </form>
  </section>;
}
