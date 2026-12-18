"""Herramientas adicionales para archivos musicales."""

import datetime
import os
import shutil
import urllib.request
from pathlib import Path

import musicbrainzngs as mb
import syncedlyrics
from mutagen.easyid3 import EasyID3
from mutagen.id3 import ID3, APIC


def procesar_musica(carpeta, operacion, cancelar=None, progreso=None):
    if not carpeta or operacion not in ('caratulas', 'fechas', 'letras'):
        raise ValueError('Selecciona una carpeta y una operación válida.')
    base = Path(carpeta).expanduser().resolve()
    if not base.is_dir():
        raise ValueError('La carpeta no existe.')
    salida = base / ('LMedia_' + operacion)
    salida.mkdir(exist_ok=True)
    hechos, errores = 0, []
    archivos = sorted(base.glob('*.mp3'))
    for indice, archivo in enumerate(archivos):
        if cancelar and cancelar.is_set():
            break
        if progreso:
            progreso(indice, len(archivos), archivo.name)
        try:
            tags = EasyID3(archivo)
            artista = tags.get('artist', [''])[0]
            titulo = tags.get('title', [''])[0]
            if not artista or not titulo:
                continue
            destino = salida / (archivo.stem + ('.lrc' if operacion == 'letras' else '.mp3'))
            if destino.exists():
                continue
            if operacion == 'letras':
                letra = syncedlyrics.search(f'{artista} {titulo}')
                if not letra:
                    continue
                with destino.open('x', encoding='utf-8') as f:
                    f.write(letra)
            elif operacion == 'fechas':
                fecha = tags.get('date', [''])[0][:10]
                if not fecha:
                    continue
                fecha = datetime.datetime.fromisoformat(fecha if len(fecha) > 4 else fecha + '-01-01').timestamp()
                with destino.open('xb') as f, archivo.open('rb') as origen:
                    shutil.copyfileobj(origen, f)
                os.utime(destino, (fecha, fecha))
            else:
                originales = ID3(archivo)
                if originales.getall('APIC'):
                    continue
                resultados = mb.search_recordings(artist=artista, recording=titulo, limit=1)
                grabaciones = resultados.get('recording-list', [])
                if not grabaciones or not grabaciones[0].get('release-list'):
                    continue
                release = grabaciones[0]['release-list'][0]['id']
                peticion = urllib.request.Request(f'https://coverartarchive.org/release/{release}/front-500',
                    headers={'User-Agent': 'LMediaDownloaderOrganizer/1.0'})
                with urllib.request.urlopen(peticion, timeout=20) as respuesta:
                    imagen = respuesta.read()
                with destino.open('xb') as f, archivo.open('rb') as origen:
                    shutil.copyfileobj(origen, f)
                etiquetas = ID3(destino)
                etiquetas.add(APIC(encoding=3, mime='image/jpeg', type=3, desc='Cover', data=imagen))
                etiquetas.save(destino)
            hechos += 1
        except Exception as error:
            errores.append(f'{archivo.name}: {error}')
    return {'hechos': hechos, 'errores': errores, 'carpeta': str(salida)}
