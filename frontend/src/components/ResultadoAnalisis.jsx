const TIPOS = {
  lugar: 'Lugar',
  actividad: 'Actividad',
  itinerario: 'Itinerario',
  otro: 'Otra consulta',
};

const formatoCOP = valor => {
  if (valor == null || !Number.isFinite(Number(valor))) return 'No indicado';
  const numero = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 0 }).format(Number(valor));
  return `$ ${numero} COP`;
};

const formatoHoras = valor => valor == null ? 'No indicado' : `${valor} h`;

const ORIGEN_ZONA = {
  usuario: 'Indicada por el usuario',
  ubicacion: 'Tomada de tu ubicación',
  no_indicada: 'No indicada',
};

const PERFILES_RUTA = {
  'foot-walking': 'A pie',
  'driving-car': 'En carro',
  'cycling-regular': 'En bicicleta',
};

const ESTADOS_RUTA = {
  ok: { texto: 'ruta real', clase: 'real' },
  estimado: { texto: 'estimación en línea recta', clase: 'estimado' },
  error: { texto: 'sin ruta', clase: 'error' },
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

export default function ResultadoAnalisis({ result }) {
  const analysis = result?.analysis;
  const tramos = Array.isArray(analysis?.tramos) ? analysis.tramos : [];
  const hayEstimacion = tramos.some(tramo => tramo.estado === 'estimado');
  const hayErrorRuta = tramos.some(tramo => tramo.estado === 'error');
  const origenZona = ['usuario', 'ubicacion'].includes(analysis?.zona_origen)
    ? analysis.zona_origen
    : (analysis?.zona_preferida ? 'usuario' : 'no_indicada');
  return (
    <div className={`panel result-panel ${result ? 'has-result' : ''}`}>
      <div className="result-top">
        <div>
          <div className="eyebrow muted">RESPUESTA DEL SISTEMA</div>
          <h3>{result ? 'Plan sugerido' : 'Aquí aparecerá tu plan'}</h3>
        </div>
        {result && <span className="mode-pill">{result.mode === 'gemini' ? 'GEMINI' : 'DEMO'}</span>}
      </div>
      {analysis ? (
        <>
          <div className="result-category">
            <div className="category-icon">✳</div>
            <div><small>TIPO DE CONSULTA</small><b>{TIPOS[analysis.tipo_consulta] || analysis.tipo_consulta}</b></div>
            {analysis.fuera_de_alcance
              ? <span className="priority p-alta">Fuera de alcance</span>
              : <span className={`priority ${analysis.informacion_suficiente ? 'p-baja' : 'p-media'}`}>{analysis.informacion_suficiente ? 'Información suficiente' : 'Faltan datos'}</span>}
          </div>
          <div className="summary-box">
            <small>RESUMEN</small><p>{analysis.resumen}</p>
          </div>
          <div className="result-facts">
            <div>
              <small>INTERESES</small>
              <div className="tag-row">
                {analysis.intereses?.length
                  ? analysis.intereses.map(interes => <span className="tag" key={interes}>{interes}</span>)
                  : <span className="muted">No indicados</span>}
              </div>
            </div>
            <div><small>PRESUPUESTO</small><p>{formatoCOP(analysis.presupuesto_cop)}</p></div>
            <div><small>TIEMPO DISPONIBLE</small><p>{formatoHoras(analysis.tiempo_disponible_horas)}</p></div>
            <div>
              <small>ZONA PREFERIDA</small>
              <p>{analysis.zona_preferida || (origenZona === 'ubicacion' ? 'Ubicación compartida' : 'No indicada')}</p>
              {origenZona !== 'no_indicada' && (
                <span className={`zone-origin ${origenZona}`}>{ORIGEN_ZONA[origenZona]}</span>
              )}
            </div>
          </div>
          <div className="recommend-box">
            <div><span>✓</span><b>Recomendación</b></div>
            <p>{analysis.recomendacion}</p>
          </div>
          {analysis.lugares_sugeridos?.length > 0 && (
            <div className="places-box">
              <small>LUGARES SUGERIDOS</small>
              <div className="place-list">
                {analysis.lugares_sugeridos.map((lugar, indice) => (
                  <article className="place-card" key={`${lugar.nombre}-${indice}`}>
                    <div className="place-head"><b>{lugar.nombre}</b><span>{lugar.tipo}</span></div>
                    <p>{lugar.motivo}</p>
                    <small className={lugar.fuente?.toLowerCase().includes('no verificado') ? 'source unverified' : 'source'}>
                      Fuente: {lugar.fuente}
                    </small>
                  </article>
                ))}
              </div>
            </div>
          )}
          {tramos.length > 0 && (
            <div className="route-box">
              <div className="route-heading">
                <div className="category-icon">↗</div>
                <div>
                  <small>RECORRIDO SUGERIDO</small>
                  <b>Tramos entre paradas consecutivas</b>
                </div>
              </div>
              {(hayEstimacion || hayErrorRuta) && (
                <p className="route-notice">
                  {hayEstimacion
                    ? 'No se pudo consultar el servicio de rutas; se muestra una estimación.'
                    : 'Algunos tramos no se pudieron calcular.'}
                </p>
              )}
              <ol className="route-list">
                {tramos.map((tramo, indice) => {
                  const estado = ESTADOS_RUTA[tramo.estado] || {
                    texto: tramo.estado,
                    clase: 'estimado',
                  };
                  return (
                    <li className="route-card" key={`${tramo.desde}-${tramo.hasta}-${indice}`}>
                      <div className="route-stops">
                        <span className="route-number">{indice + 1}</span>
                        <div>
                          <b>{tramo.desde}</b>
                          <span>→</span>
                          <b>{tramo.hasta}</b>
                        </div>
                      </div>
                      <div className="route-metrics">
                        <span>{formatoDistancia(tramo.distancia_km)}</span>
                        <span>{formatoDuracion(tramo.duracion_min)}</span>
                        <span>{PERFILES_RUTA[tramo.perfil] || tramo.perfil}</span>
                        <span className={`route-badge ${estado.clase}`}>{estado.texto}</span>
                      </div>
                      <small className="route-source">Fuente: {tramo.fuente}</small>
                    </li>
                  );
                })}
              </ol>
            </div>
          )}
          {analysis.preguntas_aclaracion?.length > 0 && (
            <div className="clarify-box">
              <b>Para afinar el plan</b>
              <ul>{analysis.preguntas_aclaracion.map((pregunta, indice) => <li key={indice}>{pregunta}</li>)}</ul>
            </div>
          )}
          {analysis.contradicciones?.length > 0 && (
            <div className="warning-box">
              <b>Contradicciones detectadas</b>
              <ul>{analysis.contradicciones.map((contradiccion, indice) => <li key={indice}>{contradiccion}</li>)}</ul>
            </div>
          )}
          {analysis.advertencias_verificacion?.length > 0 && (
            <div className="warning-box">
              <b>Advertencias del verificador</b>
              <ul>{analysis.advertencias_verificacion.map((advertencia, indice) => <li key={indice}>{advertencia}</li>)}</ul>
            </div>
          )}
          {analysis.fuera_de_alcance && (
            <div className="clarify-box">Mapa Rolo solo atiende turismo y planificación de experiencias en Bogotá.</div>
          )}
          {result.warning && <div className="clarify-box">{result.warning}</div>}
          <div className="human-note">La IA orienta; verifica horarios, precios y disponibilidad antes de viajar.</div>
        </>
      ) : (
        <div className="placeholder-result">
          <div className="placeholder-art">
            <div className="placeholder-ring r1" />
            <div className="placeholder-ring r2" />
            <span>✳</span>
          </div>
          <p>Recibirás tipo de consulta, intereses, presupuesto, tiempo, lugares sugeridos con su fuente y recomendaciones. El plan se guardará en SQLite.</p>
          <div className="placeholder-chips"><span>Intereses</span><span>Presupuesto</span><span>Lugares</span></div>
        </div>
      )}
    </div>
  );
}
