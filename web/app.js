const el = id => document.getElementById(id);
let api;
window.addEventListener('pywebviewready', async () => {
  api = window.pywebview.api;
  el('folder').value = await api.destino();
  setInterval(async () => {
    try {
      const s = await api.estado();
      el('progress').value = s.progreso;
      el('message').textContent = s.mensaje;
      el('start').disabled = s.activo;
      el('cancel').disabled = !s.activo;
    } catch (error) { el('message').textContent = String(error); }
  }, 700);
});
el('download-form').addEventListener('submit', async event => {
  event.preventDefault();
  try { await api.iniciar(el('url').value, el('type').value, el('folder').value); }
  catch (error) { el('message').textContent = String(error); }
});
el('browse').onclick = async () => { const folder = await api.elegir_carpeta(); if (folder) el('folder').value = folder; };
el('cancel').onclick = () => api.cancelar();
el('downloads').onclick = () => { el('download-page').hidden = false; el('history-page').hidden = true; };
el('history').onclick = async () => {
  const records = await api.historial();
  el('records').replaceChildren(...records.map(r => { const li = document.createElement('li'); li.textContent = `${r.fecha || ''} · ${r.tipo || ''} · ${r.titulo || ''}`; return li; }));
  el('download-page').hidden = true; el('history-page').hidden = false;
};
el('organizer').onclick = () => api.abrir_organizador();
