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
export const analizarMultimodal = datos => request('/multimodal',{method:'POST',body:datos});
export const cargarDocumento = archivo => {const f=new FormData(); f.append('archivo',archivo); return request('/documentos',{method:'POST',body:f});};
export const guardarItinerario = (id, confirmado) => request(`/itinerarios/${id}`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ confirmado }),
});
export const consultarItinerarios = () => request('/itinerarios');
export const consultarItinerario = id => request(`/itinerarios/${id}`);
export const conversar = (id,texto) => request(`/chat/${id}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({texto})});

