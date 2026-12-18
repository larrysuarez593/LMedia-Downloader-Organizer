"""Busca subtítulos para videos locales y guarda archivos SRT separados."""

import os
import subprocess
from pathlib import Path

from services.ytdlp_service import YTDLP_CMD, _FLAGS_SIN_VENTANA, ytdlp_extraer_info


def buscar_subtitulos(carpeta, cancelar=None, progreso=None):
    if not carpeta:
        raise ValueError('Selecciona una carpeta.')
    base = Path(carpeta).expanduser().resolve()
    if not base.is_dir():
        raise ValueError('La carpeta no existe.')
    salida = base / 'LMedia_subtitulos'
    salida.mkdir(exist_ok=True)
    hechos, errores = 0, []
    archivos = sorted(base.iterdir())
    for indice, video in enumerate(archivos):
        if cancelar and cancelar.is_set():
            break
        if progreso:
            progreso(indice, len(archivos), video.name)
        if not video.is_file() or video.suffix.lower() not in ('.mp4', '.mkv', '.webm', '.avi', '.mov'):
            continue
        if any(base.glob(video.stem + '*.srt')) or any(salida.glob(video.stem + '*.srt')):
            continue
        try:
            info = ytdlp_extraer_info('ytsearch1:' + video.stem, timeout=60)
            entradas = [e for e in info.get('entries', []) if e]
            if not entradas:
                continue
            url = entradas[0].get('webpage_url') or entradas[0].get('url')
            plantilla = str(salida / (video.stem.replace('%', '%%') + '.%(ext)s'))
            comando = [*YTDLP_CMD, '--skip-download', '--no-playlist', '--write-subs', '--write-auto-subs',
                       '--sub-langs', 'es,en', '--convert-subs', 'srt', '--no-overwrites', '-o', plantilla, url]
            resultado = subprocess.run(comando, capture_output=True, text=True, timeout=180,
                                       creationflags=_FLAGS_SIN_VENTANA)
            if resultado.returncode:
                raise RuntimeError(resultado.stderr.strip() or 'No se pudieron descargar los subtítulos.')
            if any(salida.glob(video.stem + '*.srt')):
                hechos += 1
        except Exception as error:
            errores.append(f'{video.name}: {error}')
    return {'hechos': hechos, 'errores': errores, 'carpeta': str(salida)}
