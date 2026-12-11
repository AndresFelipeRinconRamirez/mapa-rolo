import { useCallback, useEffect, useState } from 'react';
import ResultadoAnalisis from './ResultadoAnalisis';
import { consultarItinerarios } from '../services/api';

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

const formatoDistancia = valor => {
  if (valor == null || !Number.isFinite(Number(valor))) return 'Distancia no disponible';
  const km = Number(valor);
  return km < 1 ? `${Math.round(km * 1000)} m` : `${km.toFixed(1)} km`;
};

export default function Historial({ reportes, loading, error, onRefresh }) {
  const [seccion, setSeccion] = useState('planes');
  const [itinerarios, setItinerarios] = useState([]);
  const [itinerariosLoading, setItinerariosLoading] = useState(false);
  const [itinerariosError, setItinerariosError] = useState('');

  const cargarItinerarios = useCallback(async () => {
    setItinerariosLoading(true);
    setItinerariosError('');
    try {
      setItinerarios(await consultarItinerarios());
    } catch (err) {
      setItinerariosError(err.message);
    } finally {
      setItinerariosLoading(false);
    }
  }, []);

  useEffect(() => {
    if (seccion === 'itinerarios') {
      cargarItinerarios();
    }
  }, [seccion, cargarItinerarios]);

  function actualizar() {
    if (seccion === 'planes') {
      onRefresh();
    } else {
      cargarItinerarios();
    }
  }

  const estaCargando = seccion === 'planes' ? loading : itinerariosLoading;
  const errorActual = seccion === 'planes' ? error : itinerariosError;

  return <section className="panel history-panel">
    <div className="section-head">
      <div>
        <h2>Historial de planes</h2>
        <p>Los planes y los itinerarios confirmados se conservan aunque reinicies el servidor.</p>
      </div>
      <button className="outline-btn" onClick={actualizar} disabled={estaCargando}>Actualizar</button>
    </div>

    <div className="history-tabs" role="tablist" aria-label="Historial">
      <button
        type="button"
        role="tab"
        aria-selected={seccion === 'planes'}
        className={`history-tab ${seccion === 'planes' ? 'selected' : ''}`}
        onClick={() => setSeccion('planes')}
      >
        Planes <span>{reportes.length}</span>
      </button>
      <button
        type="button"
        role="tab"
        aria-selected={seccion === 'itinerarios'}
        className={`history-tab ${seccion === 'itinerarios' ? 'selected' : ''}`}
        onClick={() => setSeccion('itinerarios')}
      >
        Itinerarios guardados <span>{itinerarios.length}</span>
      </button>
    </div>

    {errorActual && <p className="error-box">{errorActual}</p>}

    {estaCargando ? <p>Cargando historial…</p> : seccion === 'planes' ? (
      reportes.length === 0 ? <p>No hay planes registrados.</p> : (
        [...reportes].reverse().map(reporte => (
          <details className="history-entry" key={reporte.id}>
            <summary>#{reporte.id} · {reporte.subject} · {reporte.analysis?.tipo_consulta || 'plan'}</summary>
            <p>{reporte.description}</p>
            <ResultadoAnalisis result={reporte} />
          </details>
        ))
      )
    ) : (
      itinerarios.length === 0 ? <p>No hay itinerarios guardados todavía.</p> : (
        itinerarios.map(itinerario => (
          <details className="history-entry saved-itinerary" key={itinerario.id}>
            <summary>#{itinerario.id} · {itinerario.nombre} · {formatoFecha(itinerario.fecha)}</summary>
            <div className="itinerary-meta">
              <span>Lugares: {itinerario.lugares?.length || 0}</span>
              <span>Tramos: {itinerario.tramos?.length || 0}</span>
              <span>Plan #{itinerario.reporte}</span>
            </div>

            <div className="modal-section">
              <small>LUGARES GUARDADOS</small>
              <ol className="modal-list">
                {(itinerario.lugares || []).map((lugar, indice) => (
                  <li key={`${lugar.nombre}-${indice}`}>
                    <b>{lugar.nombre}</b>
                    <span>{lugar.tipo}</span>
                  </li>
                ))}
              </ol>
            </div>

            <div className="modal-section">
              <small>TRAMOS GUARDADOS</small>
              {(itinerario.tramos || []).length > 0 ? (
                <ol className="modal-route">
                  {itinerario.tramos.map((tramo, indice) => (
                    <li key={`${tramo.desde}-${tramo.hasta}-${indice}`}>
                      <b>{tramo.desde} → {tramo.hasta}</b>
                      <span>{formatoDistancia(tramo.distancia_km)} · {tramo.estado === 'ok' ? 'ruta real' : 'estimación en línea recta'}</span>
                    </li>
                  ))}
                </ol>
              ) : <p className="modal-empty">Sin tramos calculados.</p>}
            </div>

            {itinerario.resumen_verificable && (
              <p className="itinerary-hash"><b>Resumen verificable:</b> {itinerario.resumen_verificable}</p>
            )}
            {itinerario.hash && (
              <code className="itinerary-hash" title={itinerario.hash}>sha256: {itinerario.hash}</code>
            )}
          </details>
        ))
      )
    )}
  </section>;
}
