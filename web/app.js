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
function page(id) { for (const name of ['download-page', 'history-page', 'organizer-page']) el(name).hidden = name !== id; }
el('downloads').onclick = () => page('download-page');
el('history').onclick = async () => {
  const records = await api.historial();
  el('records').replaceChildren(...records.map(r => { const li = document.createElement('li'); li.textContent = `${r.fecha || ''} · ${r.tipo || ''} · ${r.titulo || ''}`; return li; }));
  page('history-page');
};
el('organizer').onclick = () => page('organizer-page');
el('legacy').onclick = () => api.abrir_organizador();
el('org-browse').onclick = async () => { const folder = await api.elegir_carpeta(); if (folder) el('org-folder').value = folder; };
el('organizer-form').onsubmit = async event => {
  event.preventDefault();
  try { await api.iniciar_organizacion(el('org-folder').value, el('org-phase').value); }
  catch (error) { el('org-message').textContent = String(error); }
};
el('org-cancel').onclick = () => api.cancelar_organizacion();
setInterval(async () => {
  if (!api) return;
  try {
    const state = await api.estado_organizacion();
    el('org-progress').value = state.progreso;
    el('org-message').textContent = state.mensaje;
    el('org-start').disabled = state.activo;
    el('org-cancel').disabled = !state.activo;
  } catch (error) { el('org-message').textContent = String(error); }
}, 900);
