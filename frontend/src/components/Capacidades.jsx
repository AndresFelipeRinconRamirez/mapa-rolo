import { useEffect, useState } from 'react';
import { cargarDocumento, guardarItinerario, conversar } from '../services/api';
import TrazaAgentes from './TrazaAgentes';

const PERFILES_RUTA = {
  'foot-walking': 'A pie',
  'driving-car': 'En carro',
  'cycling-regular': 'En bicicleta',
};

const formatoDistancia = valor => {
  if (valor == null || !Number.isFinite(Number(valor))) return 'Distancia no disponible';
  const km = Number(valor);
  return km < 1 ? `${Math.round(km * 1000)} m` : `${km.toFixed(1)} km`;
};

const formatoDuracion = valor => {
  if (valor == null || !Number.isFinite(Number(valor))) return 'Tiempo no disponible';
  const minutos = Number(valor);
  if (minutos < 60) return `${Math.round(minutos)} min`;
  const horas = Math.floor(minutos / 60);
  const resto = Math.round(minutos % 60);
  return resto ? `${horas} h ${resto} min` : `${horas} h`;
};

const formatoFecha = fecha => {
  if (!fecha) return 'fecha no disponible';
  try {
    return new Intl.DateTimeFormat('es-CO', {
      dateStyle: 'medium',
      timeStyle: 'short',
    }).format(new Date(fecha));
  } catch {
    return fecha;
  }
};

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
  const [texto, T] = useState('');
  const [mensajes, M] = useState([]);
  const [estado, E] = useState('');
  const [busy, B] = useState(false);
  const [traza, setTraza] = useState(result?.traza || []);
  const [modalAbierto, setModalAbierto] = useState(false);
  const [guardando, setGuardando] = useState(false);
  const [guardado, setGuardado] = useState(null);

  const analysis = result?.analysis;
  const lugares = analysis?.lugares_sugeridos || [];
  const tramos = analysis?.tramos || [];
  const planNombre = result?.subject || analysis?.resumen || 'Plan sin título';
  const puedeGuardar = Boolean(
    result
    && !analysis?.fuera_de_alcance
    && analysis?.informacion_suficiente
    && lugares.length > 0,
  );

  useEffect(() => {
    setTraza(result?.traza || []);
    setGuardado(null);
    setModalAbierto(false);
    E('');
  }, [result?.id, result?.traza]);

  useEffect(() => {
    if (!modalAbierto) return undefined;
    const alPresionarEscape = evento => {
      if (evento.key === 'Escape' && !guardando) setModalAbierto(false);
    };
    window.addEventListener('keydown', alPresionarEscape);
    return () => window.removeEventListener('keydown', alPresionarEscape);
  }, [modalAbierto, guardando]);

  if (!result) return null;

  async function confirmarGuardado() {
    setGuardando(true);
    E('');
    try {
      const r = await guardarItinerario(result.id, true);
      setGuardado(r);
      setModalAbierto(false);
      if (r.traza_accion) {
        setTraza(actual => [...actual, r.traza_accion]);
      }
      E(`Itinerario ${r.id} guardado · ${formatoFecha(r.fecha)}`);
    } catch (e) {
      E(e.message);
    } finally {
      setGuardando(false);
    }
  }

  return <section className="panel form-panel followup-panel">
    <div className="panel-heading">
      <span className="step-pill">02</span>
      <div>
        <h3>Plan {result.id}: seguimiento</h3>
        <p>Revisa la trazabilidad, guarda el itinerario o pregunta sobre tu plan.</p>
      </div>
    </div>

    <details className="trace-box" open>
      <summary>Trazabilidad y fuentes</summary>
      <div className="trace-content">
        <TrazaAgentes traza={traza} />
      </div>
    </details>

    {puedeGuardar && <button
      type="button"
      className="outline-btn"
      disabled={guardando || Boolean(guardado)}
      onClick={() => setModalAbierto(true)}
    >
      {guardado ? 'Itinerario guardado' : 'Guardar itinerario'}
    </button>}

    {guardado && <div className="saved-box" aria-live="polite">
      <b>Itinerario #{guardado.id} guardado</b>
      <span>{formatoFecha(guardado.fecha)}</span>
      {guardado.resumen_verificable && <small>{guardado.resumen_verificable}</small>}
      {guardado.hash && <code title={guardado.hash}>hash: {guardado.hash.slice(0, 20)}…</code>}
    </div>}

    {modalAbierto && <div
      className="modal-backdrop"
      onMouseDown={evento => {
        if (evento.target === evento.currentTarget && !guardando) setModalAbierto(false);
      }}
    >
      <div className="confirm-modal" role="dialog" aria-modal="true" aria-labelledby="confirmar-guardado-titulo">
        <div className="modal-head">
          <div>
            <div className="eyebrow muted">CONFIRMACIÓN DEL USUARIO</div>
            <h3 id="confirmar-guardado-titulo">Guardar itinerario</h3>
          </div>
          <button
            type="button"
            className="modal-close"
            aria-label="Cerrar confirmación"
            disabled={guardando}
            onClick={() => setModalAbierto(false)}
          >×</button>
        </div>

        <p className="modal-copy">
          Revisa lo que se guardará. El itinerario quedará registrado con una fecha y una huella verificable.
        </p>

        <div className="modal-section">
          <small>PLAN</small>
          <b>{planNombre}</b>
        </div>

        <div className="modal-section">
          <small>LUGARES ({lugares.length})</small>
          <ol className="modal-list">
            {lugares.map((lugar, indice) => (
              <li key={`${lugar.nombre}-${indice}`}>
                <b>{lugar.nombre}</b>
                <span>{lugar.tipo}</span>
              </li>
            ))}
          </ol>
        </div>

        <div className="modal-section">
          <small>TRAMOS ({tramos.length})</small>
          {tramos.length > 0 ? <ol className="modal-route">
            {tramos.map((tramo, indice) => (
              <li key={`${tramo.desde}-${tramo.hasta}-${indice}`}>
                <b>{tramo.desde} → {tramo.hasta}</b>
                <span>{formatoDistancia(tramo.distancia_km)} · {formatoDuracion(tramo.duracion_min)} · {PERFILES_RUTA[tramo.perfil] || tramo.perfil}</span>
              </li>
            ))}
          </ol> : <p className="modal-empty">Sin tramos calculados para este plan.</p>}
        </div>

        <div className="modal-actions">
          <button
            type="button"
            className="outline-btn"
            disabled={guardando}
            onClick={() => setModalAbierto(false)}
          >Cancelar</button>
          <button
            type="button"
            className="primary-btn"
            disabled={guardando}
            onClick={confirmarGuardado}
          >{guardando ? 'Guardando…' : 'Confirmar y guardar'}</button>
        </div>
      </div>
    </div>}

    <p className="form-note" aria-live="polite">{estado}</p>

    <h3 className="chat-title">Pregunta sobre tu plan</h3>
    <div className="chat-log">
      {mensajes.map((mensaje, indice) => (
        <p className="chat-message" key={indice}><b>{mensaje.rol}:</b> {mensaje.texto}</p>
      ))}
    </div>
    <form className="chat-form" onSubmit={async evento => {
      evento.preventDefault();
      if (!texto.trim()) return;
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
      <input required value={texto} onChange={evento => T(evento.target.value)} placeholder="Ej. ¿Qué puedo hacer si llueve?" />
      <button className="primary-btn" disabled={busy}>Consultar</button>
    </form>
  </section>;
}
