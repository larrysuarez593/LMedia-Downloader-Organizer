const el = id => document.getElementById(id);
let api;
window.addEventListener('pywebviewready', async () => {
  api = window.pywebview.api;
  const prefs = await api.preferencias();
  el('folder').value = prefs.carpeta_destino;
  el('default-folder').value = prefs.carpeta_destino;
  el('theme').value = prefs.tema_web;
  document.documentElement.dataset.theme = prefs.tema_web;
  el('settings-language').value = prefs.idioma_actual;
  el('settings-subs').value = el('languages').value = prefs.idioma_subtitulos;
  el('settings-quality').value = el('quality').value = prefs.calidad_web;
  el('settings-format').value = prefs.formato_web;
  el('format').value = prefs.formato_web;
  el('settings-speed').value = el('speed').value = String(prefs.velocidad_web);
  applyLanguage(prefs.idioma_actual);
  const info = await api.informacion();
  el('version-info').textContent = `LMedia ${info.version} · yt-dlp ${info.ytdlp}`;
  setInterval(async () => {
    try {
      const s = await api.estado();
      el('progress').value = s.progreso;
      el('message').textContent = s.mensaje;
      el('start').disabled = s.activo;
      el('cancel').disabled = !s.activo;
      el('pause').disabled = !s.activo;
      el('pause').textContent = s.pausado ? 'Reanudar' : 'Pausar';
    } catch (error) { el('message').textContent = String(error); }
  }, 700);
});
const queue = [];
function renderQueue() {
  el('queue').replaceChildren(...queue.map((url, index) => {
    const item = document.createElement('li'); item.append(document.createTextNode(url + ' '));
    for (const [label, action] of [['↑', () => { if (index) [queue[index-1], queue[index]] = [queue[index], queue[index-1]]; }],
      ['↓', () => { if (index + 1 < queue.length) [queue[index+1], queue[index]] = [queue[index], queue[index+1]]; }],
      ['Quitar', () => queue.splice(index, 1)]]) {
      const button = document.createElement('button'); button.type = 'button'; button.textContent = label;
      button.onclick = () => { action(); renderQueue(); }; item.append(button);
    }
    return item;
  }));
}
function addUrl() {
  const value = el('url').value.trim();
  if (!value) return;
  if (!/^https?:\/\//i.test(value)) throw new Error('Introduce un enlace HTTP o HTTPS.');
  queue.push(value); el('url').value = ''; renderQueue();
}
function formats() {
  const list = el('type').value === 'video' ? ['mp4', 'mkv', 'webm'] : ['mp3', 'm4a', 'wav', 'ogg', 'flac'];
  el('format').replaceChildren(...list.map(value => { const option = document.createElement('option'); option.value = value; option.textContent = value.toUpperCase(); return option; }));
  el('quality').disabled = el('type').value !== 'video';
}
el('type').onchange = formats; formats();
el('queue-add').onclick = () => { try { addUrl(); } catch (error) { el('message').textContent = String(error); } };
el('playlist').onclick = async () => {
  try { const urls = await api.expandir_playlist(el('url').value.trim()); queue.push(...urls.filter(Boolean)); el('url').value = ''; renderQueue(); }
  catch (error) { el('message').textContent = String(error); }
};
el('download-form').addEventListener('submit', async event => {
  event.preventDefault();
  try {
    addUrl();
    const clip = el('clip').checked;
    await api.iniciar([...queue], el('folder').value, {tipo: el('type').value, formato: el('format').value,
      altura: el('quality').value, limite: Number(el('speed').value), subtitulos: el('subs').checked,
      idiomas: el('languages').value, miniatura: el('thumbnail').checked, letras: el('lyrics').checked,
      inicio: clip ? el('clip-start').value : '', fin: clip ? el('clip-end').value : ''});
    queue.length = 0; renderQueue();
  } catch (error) { el('message').textContent = String(error); }
});
el('pause').onclick = async () => { try { await api.pausar(); } catch (error) { el('message').textContent = String(error); } };
el('browse').onclick = async () => { const folder = await api.elegir_carpeta(); if (folder) el('folder').value = folder; };
el('cancel').onclick = () => api.cancelar();
function page(id) { for (const name of ['download-page', 'history-page', 'organizer-page', 'settings-page']) el(name).hidden = name !== id; }
el('downloads').onclick = () => page('download-page');
let historyRecords = [];
function renderHistory() {
  const query = el('history-search').value.toLowerCase();
  const rows = historyRecords.filter(r => `${r.titulo || ''} ${r.tipo || ''}`.toLowerCase().includes(query));
  el('records').replaceChildren(...rows.map(r => {
    const li = document.createElement('li');
    li.append(document.createTextNode(`${r.fecha || ''} · ${r.tipo || ''} · ${r.titulo || ''} `));
    for (const [name, action] of [['Abrir', () => api.abrir_historial(r.id)],
      ['Carpeta', () => api.abrir_historial(r.id, true)], ['Eliminar archivo', async () => {
        if (confirm('¿Eliminar permanentemente el archivo y su registro?')) { await api.eliminar_archivo_historial(r.id); await loadHistory(); }
      }], ['Quitar', async () => {
        if (confirm('¿Quitar este registro del historial?')) { await api.quitar_historial(r.id); await loadHistory(); }
      }]]) {
      const button = document.createElement('button'); button.textContent = name;
      button.onclick = async () => { try { await action(); } catch (error) { el('history-message').textContent = String(error); } };
      li.append(button);
    }
    return li;
  }));
}
async function loadHistory() { historyRecords = await api.historial(); renderHistory(); }
el('history').onclick = async () => { page('history-page'); await loadHistory(); };
el('history-search').oninput = renderHistory;
el('history-import').onclick = async () => {
  try { const count = await api.importar_historial(); await loadHistory(); el('history-message').textContent = `Importados: ${count}`; }
  catch (error) { el('history-message').textContent = String(error); }
};
el('history-export').onclick = async () => {
  try { await api.exportar_historial(); } catch (error) { el('history-message').textContent = String(error); }
};
el('organizer').onclick = () => page('organizer-page');
el('legacy').onclick = () => api.abrir_organizador();
el('org-browse').onclick = async () => { const folder = await api.elegir_carpeta(); if (folder) el('org-folder').value = folder; };
let currentTask = false;
let wasOrganizing = false;
function showProposals(proposals) {
  el('metadata-list').replaceChildren(...proposals.map(p => {
    const label = document.createElement('label');
    const box = document.createElement('input'); box.type = 'checkbox'; box.value = p.id; box.checked = true;
    label.append(box, document.createTextNode(` ${p.archivo} · ${JSON.stringify(p.cambios)}`));
    return label;
  }));
  el('metadata-panel').hidden = false;
}
el('organizer-form').onsubmit = async event => {
  event.preventDefault();
  try {
    const phase = el('org-phase').value;
    el('metadata-panel').hidden = true;
    if (['pista_genero', 'compositores', 'subtitulos', 'caratulas', 'fechas', 'letras'].includes(phase)) {
      await api.iniciar_busqueda(el('org-folder').value, phase);
      currentTask = true;
      el('org-start').disabled = true; el('org-cancel').disabled = false;
    } else await api.iniciar_organizacion(el('org-folder').value, phase);
  } catch (error) { el('org-message').textContent = String(error); }
};
el('org-cancel').onclick = () => currentTask ? api.cancelar_busqueda() : api.cancelar_organizacion();
setInterval(async () => {
  if (!api) return;
  try {
    const state = currentTask ? await api.estado_busqueda() : await api.estado_organizacion();
    el('org-progress').value = state.progreso;
    if (state.activo || currentTask || wasOrganizing) el('org-message').textContent = state.mensaje;
    el('org-start').disabled = state.activo;
    el('org-cancel').disabled = !state.activo;
    if (currentTask && !state.activo) {
      if (Array.isArray(state.resultado)) {
        showProposals(state.resultado);
        el('org-message').textContent = `${state.resultado.length} propuestas encontradas`;
      } else if (state.resultado) {
        const r = state.resultado;
        el('org-message').textContent = `Procesados: ${r.hechos}. ${r.carpeta} · ${r.errores.join(' · ')}`;
      }
      currentTask = false;
    }
    if (!currentTask) wasOrganizing = state.activo;
  } catch (error) { el('org-message').textContent = String(error); }
}, 900);

el('settings').onclick = () => page('settings-page');
el('settings-browse').onclick = async () => { const folder = await api.elegir_carpeta(); if (folder) el('default-folder').value = folder; };
el('settings-form').onsubmit = async event => {
  event.preventDefault();
  try {
    const prefs = await api.guardar_ajustes(el('default-folder').value, el('theme').value, {
      idioma_actual: el('settings-language').value, idioma_subtitulos: el('settings-subs').value,
      calidad_web: el('settings-quality').value, formato_web: el('settings-format').value,
      velocidad_web: Number(el('settings-speed').value)
    });
    el('folder').value = prefs.carpeta_destino;
    document.documentElement.dataset.theme = prefs.tema_web;
    el('quality').value = prefs.calidad_web; el('format').value = prefs.formato_web;
    el('speed').value = String(prefs.velocidad_web); el('languages').value = prefs.idioma_subtitulos;
    applyLanguage(prefs.idioma_actual);
    el('settings-message').textContent = 'Preferencias guardadas';
  } catch (error) { el('settings-message').textContent = String(error); }
};

el('metadata-save').onclick = async () => {
  const ids = [...el('metadata-list').querySelectorAll('input:checked')].map(box => box.value);
  try {
    const result = await api.guardar_metadatos(ids);
    el('metadata-list').replaceChildren();
    el('org-message').textContent = `Copias guardadas: ${result.guardados}. ${result.errores.join(' · ')}`;
  } catch (error) { el('org-message').textContent = String(error); }
};

function applyLanguage(language) {
  const translations = {'Descargas':'Downloads','Historial':'History','Organizador':'Organizer','Ajustes':'Settings',
    'Enlace':'Link','Tipo':'Type','Formato':'Format','Calidad de video':'Video quality','Límite de velocidad':'Speed limit',
    'Carpeta de destino':'Destination folder','Elegir':'Browse','Cancelar':'Cancel','Pausar':'Pause','Descargar cola':'Download queue',
    'Agregar a la cola':'Add to queue','Expandir lista':'Expand playlist','Carpeta predeterminada':'Default folder','Guardar':'Save',
    'Idioma de interfaz':'Interface language','Idioma de subtítulos':'Subtitle language','Calidad de video':'Video quality',
    'Formato de video':'Video format','Velocidad':'Speed','Buscar':'Search','Importar':'Import','Exportar':'Export',
    'Carpeta de medios':'Media folder','Operación':'Operation','Iniciar':'Start','Tema':'Theme'};
  if (!window.originalTexts) {
    window.originalTexts = [...document.querySelectorAll('button, h2, label')].filter(node => node.childElementCount === 0)
      .map(node => [node, node.textContent.trim()]);
  }
  for (const [node, original] of window.originalTexts) node.textContent = language === 'en' ? (translations[original] || original) : original;
  document.documentElement.lang = language;
}

el('update-ytdlp').onclick = async () => {
  el('update-ytdlp').disabled = true;
  try {
    el('settings-message').textContent = 'Actualizando yt-dlp…';
    const version = await api.actualizar_ytdlp();
    el('settings-message').textContent = `yt-dlp actualizado a ${version}`;
  } catch (error) { el('settings-message').textContent = String(error); }
  finally { el('update-ytdlp').disabled = false; }
};
