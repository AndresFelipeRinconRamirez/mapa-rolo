const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api';

async function request(path, options) {
  const response = await fetch(`${API}${path}`, options);
  const data = await response.json();
  if (!response.ok) {
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Solicitud inválida o error del servidor');
  }
  return data;
}

export const consultarEstado = () => request('/health');
export const consultarReportes = () => request('/reportes');
export function analizarReporte(subject, description) {
  return request('/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ subject, description }),
  });
}
