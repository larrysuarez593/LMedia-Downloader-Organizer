"""Cola y controles de descarga de la interfaz web."""

import os
import threading
import tempfile
from pathlib import Path
import time
import uuid
from urllib.parse import urlparse

import imageio_ffmpeg
import psutil
import syncedlyrics

from config.paths import CARPETA_VIDEOS
from services.history_store import cargar_historial, guardar_historial
from services.ytdlp_service import ytdlp_descargar, ytdlp_extraer_info


class DescargasWeb:
    def __init__(self):
        self._lock = threading.Lock()
        self._cancelar = threading.Event()
        self._pid = None
        self._estado = {"activo": False, "pausado": False, "progreso": 0, "mensaje": "Listo"}

    def estado(self):
        with self._lock:
            return dict(self._estado)

    def _actualizar(self, **datos):
        with self._lock:
            self._estado.update(datos)

    def _procesos(self):
        with self._lock:
            pid = self._pid
        if not pid:
            return []
        try:
            proceso = psutil.Process(pid)
            return proceso.children(recursive=True) + [proceso]
        except psutil.NoSuchProcess:
            return []

    def pausar(self):
        procesos = self._procesos()
        if not procesos:
            raise RuntimeError('La descarga aún se está preparando.')
        pausado = self.estado()['pausado']
        for proceso in procesos:
            try:
                proceso.resume() if pausado else proceso.suspend()
            except psutil.NoSuchProcess:
                pass
        self._actualizar(pausado=not pausado, mensaje='Descargando' if pausado else 'En pausa')
        return self.estado()

    def cancelar(self):
        self._cancelar.set()
        for proceso in self._procesos():
            try:
                proceso.kill()
            except psutil.NoSuchProcess:
                pass
        return self.estado()

    def iniciar_cola(self, urls, carpeta, opciones):
        if not isinstance(urls, list) or not urls or len(urls) > 500:
            raise ValueError('Agrega entre 1 y 500 enlaces.')
        for url in urls:
            direccion = urlparse(url)
            if direccion.scheme not in ('http', 'https') or not direccion.netloc:
                raise ValueError('Todos los enlaces deben usar HTTP o HTTPS.')
        tipo = opciones.get('tipo', 'video')
        formato = opciones.get('formato', 'mp4' if tipo == 'video' else 'mp3').lower()
        if tipo not in ('video', 'audio') or formato not in ({'mp4', 'mkv', 'webm'} if tipo == 'video' else {'mp3', 'm4a', 'wav', 'ogg', 'flac'}):
            raise ValueError('Formato inválido.')
        altura = opciones.get('altura', '')
        if altura not in ('', '2160', '1440', '1080', '720'):
            raise ValueError('Calidad inválida.')
        limite = opciones.get('limite') or 0
        if limite not in (0, 512000, 1048576, 2097152, 5242880, 10485760):
            raise ValueError('Límite de velocidad inválido.')
        inicio, fin = opciones.get('inicio', ''), opciones.get('fin', '')
        def segundos(valor):
            partes = str(valor).split(':')
            if not 1 <= len(partes) <= 3 or not all(p.isdigit() for p in partes):
                raise ValueError('Usa tiempos en formato HH:MM:SS.')
            return sum(int(p) * 60 ** i for i, p in enumerate(reversed(partes)))
        if inicio or fin:
            if not inicio or not fin or segundos(fin) <= segundos(inicio):
                raise ValueError('El fin debe ser posterior al inicio.')
        carpeta = os.path.abspath(carpeta or CARPETA_VIDEOS)
        os.makedirs(carpeta, exist_ok=True)
        with self._lock:
            if self._estado['activo']:
                raise RuntimeError('Ya hay una descarga en curso.')
            self._cancelar.clear()
            self._estado = {'activo': True, 'pausado': False, 'progreso': 0, 'mensaje': 'Preparando'}
        threading.Thread(target=self._ejecutar, args=(urls, carpeta, opciones), daemon=True).start()
        return self.estado()

    def _ejecutar(self, urls, carpeta, opciones):
        tipo = opciones.get('tipo', 'video')
        formato = opciones.get('formato', 'mp4' if tipo == 'video' else 'mp3').lower()
        errores = []
        for indice, url in enumerate(urls):
            if self._cancelar.is_set():
                break
            try:
                self._actualizar(progreso=0, mensaje=f'Preparando {indice + 1}/{len(urls)}')
                info = ytdlp_extraer_info(url, ['--no-playlist'], timeout=60)
                if self._cancelar.is_set():
                    break
                titulo = info.get('title') or 'Descarga'
                altura = opciones.get('altura')
                filtro = f'[height<={altura}]' if altura else ''
                selector = f'bestvideo{filtro}+bestaudio/best{filtro}' if tipo == 'video' else 'bestaudio/best'
                extras = ['--merge-output-format', formato, '--remux-video', formato] if tipo == 'video' else ['-x', '--audio-format', formato]
                if opciones.get('subtitulos') and tipo == 'video':
                    extras += ['--write-subs', '--write-auto-subs', '--sub-langs', opciones.get('idiomas') or 'es,en', '--convert-subs', 'srt']
                if opciones.get('inicio') and opciones.get('fin'):
                    extras += ['--download-sections', f"*{opciones['inicio']}-{opciones['fin']}"]
                if opciones.get('miniatura'):
                    extras += ['--write-thumbnail']
                def progreso(datos):
                    if datos.get('status') == 'downloading':
                        self._actualizar(progreso=datos.get('_pct_directo', 0), mensaje=f'Descargando {indice + 1}/{len(urls)}: {titulo}')
                def pid_actual(pid):
                    with self._lock:
                        self._pid = pid
                with tempfile.TemporaryDirectory() as temporal:
                    lista = Path(temporal) / 'archivos.txt'
                    extras += ['--no-simulate', '--print-to-file', 'after_move:filepath', str(lista)]
                    ytdlp_descargar(url, selector, os.path.join(carpeta, '%(title)s.%(ext)s'), progreso,
                                    self._cancelar, ffmpeg_location=imageio_ffmpeg.get_ffmpeg_exe(),
                                    ratelimit=opciones.get('limite') or None, args_extra=extras, on_pid=pid_actual)
                    ruta = lista.read_text(encoding='utf-8').splitlines()[-1] if lista.exists() and lista.stat().st_size else ''
                if tipo == 'audio' and opciones.get('letras') and ruta:
                    try:
                        letra = syncedlyrics.search(f"{info.get('artist') or info.get('uploader') or ''} {titulo}")
                        if letra:
                            with Path(ruta).with_suffix('.lrc').open('x', encoding='utf-8') as archivo:
                                archivo.write(letra)
                    except (OSError, RuntimeError):
                        pass
                try:
                    historial = cargar_historial()
                except FileNotFoundError:
                    historial = []
                historial.insert(0, {'id': uuid.uuid4().hex, 'tipo': tipo.upper(), 'titulo': titulo,
                                     'fecha': time.strftime('%Y-%m-%d'), 'url': url, 'ruta': ruta, 'carpeta': carpeta})
                guardar_historial(historial[:200])
            except Exception as error:
                errores.append(f'{url}: {error}')
            finally:
                with self._lock:
                    self._pid = None
        mensaje = 'Cancelada' if self._cancelar.is_set() else ('Finalizada. ' + ' · '.join(errores) if errores else 'Cola completada')
        self._actualizar(activo=False, pausado=False, progreso=100 if not errores and not self._cancelar.is_set() else 0, mensaje=mensaje)

    def expandir_playlist(self, url):
        direccion = urlparse(url)
        if direccion.scheme not in ('http', 'https') or not direccion.netloc:
            raise ValueError('Enlace inválido.')
        info = ytdlp_extraer_info(url, ['--flat-playlist'], timeout=180)
        return [e.get('webpage_url') or e.get('url') for e in info.get('entries', []) if e and (e.get('webpage_url') or e.get('url'))][:500]
