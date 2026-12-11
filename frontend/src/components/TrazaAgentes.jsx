const TIPOS = {
  agente: 'Agente',
  herramienta: 'Herramienta',
  decision_orquestador: 'Decisión del orquestador',
  accion: 'Acción',
};

const ESTADOS = {
  ok: 'OK',
  estimado: 'Estimado',
  error: 'Error',
};

function resumir(valor, limite = 520) {
  if (valor == null) return 'Sin datos';
  if (typeof valor === 'string') {
    return valor.length > limite ? `${valor.slice(0, limite - 1)}…` : valor;
  }
  try {
    const texto = JSON.stringify(valor, null, 2);
    return texto.length > limite ? `${texto.slice(0, limite - 1)}…` : texto;
  } catch {
    return String(valor);
  }
}

function normalizar(paso, indice) {
  const tipo = paso.tipo
    || (paso.agente ? 'agente' : paso.herramienta ? 'herramienta' : 'paso');
  const nombre = paso.nombre || paso.agente || paso.herramienta || `Paso ${indice + 1}`;
  return {
    ...paso,
    tipo,
    nombre,
    entrada: paso.entrada ?? paso.parametros,
  };
}

export default function TrazaAgentes({ traza }) {
  const pasos = Array.isArray(traza) ? traza : [];
  if (!pasos.length) {
    return <p className="trace-empty">Todavía no hay pasos registrados.</p>;
  }

  return (
    <ol className="trace-list">
      {pasos.map((original, indice) => {
        const paso = normalizar(original, indice);
        const decision = paso.tipo === 'decision_orquestador';
        const estado = ESTADOS[paso.estado] || paso.estado || 'OK';
        return (
          <li
            className={`trace-step ${decision ? 'decision' : ''} ${paso.tipo === 'accion' ? 'action' : ''}`}
            key={`${paso.nombre}-${indice}`}
          >
            <div className="trace-step-head">
              <span className="trace-type">{TIPOS[paso.tipo] || paso.tipo}</span>
              <b>{paso.nombre}</b>
              {paso.intento != null && <span className="trace-attempt">Intento {paso.intento}</span>}
              <span className={`trace-state ${paso.estado || 'ok'}`}>{estado}</span>
              {Number.isFinite(Number(paso.duracion_ms)) && (
                <span className="trace-duration">{Math.round(Number(paso.duracion_ms))} ms</span>
              )}
            </div>
            {paso.motivo && (
              <p className="trace-motivo"><b>Motivo:</b> {paso.motivo}</p>
            )}
            <div className="trace-values">
              <div>
                <span>Entrada resumida</span>
                <code>{resumir(paso.entrada)}</code>
              </div>
              <div>
                <span>Resultado resumido</span>
                <code>{resumir(paso.resultado)}</code>
              </div>
            </div>
            {paso.confirmada_por_usuario && (
              <span className="trace-confirmed">Confirmada por el usuario</span>
            )}
          </li>
        );
      })}
    </ol>
  );
}
