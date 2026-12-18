"""Propuestas de etiquetas musicales mediante MusicBrainz."""

import shutil
import uuid
from pathlib import Path

import musicbrainzngs as mb
from mutagen.easyid3 import EasyID3

mb.set_useragent('LMediaDownloaderOrganizer', '1.0')


class MetadatosWeb:
    def __init__(self):
        self._propuestas = {}

    def consultar(self, carpeta, tipo, cancelar=None, progreso=None):
        if not carpeta or tipo not in ('pista_genero', 'compositores'):
            raise ValueError('Selecciona una carpeta y una operación válida.')
        base = Path(carpeta).expanduser().resolve()
        if not base.is_dir():
            raise ValueError('La carpeta no existe.')
        propuestas = {}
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
                resultado = mb.search_recordings(artist=artista, recording=titulo, limit=1)
                grabaciones = resultado.get('recording-list', [])
                if not grabaciones:
                    continue
                grabacion = grabaciones[0]
                cambios = {}
                if tipo == 'pista_genero':
                    if not tags.get('genre') and grabacion.get('tag-list'):
                        cambios['genre'] = [grabacion['tag-list'][0]['name'].title()]
                    if not tags.get('tracknumber') and grabacion.get('release-list'):
                        release = mb.get_release_by_id(grabacion['release-list'][0]['id'], includes=['recordings'])['release']
                        for medio in release.get('medium-list', []):
                            for pista in medio.get('track-list', []):
                                if pista.get('recording', {}).get('id') == grabacion['id']:
                                    cambios['tracknumber'] = [str(pista['number'])]
                                    break
                            if 'tracknumber' in cambios:
                                break
                elif not tags.get('composer'):
                    detalles = mb.get_recording_by_id(grabacion['id'], includes=['work-rels', 'artist-rels'])['recording']
                    nombres = []
                    def recoger(relaciones):
                        for relacion in relaciones:
                            if relacion.get('type') in ('composer', 'writer', 'lyricist') and 'artist' in relacion:
                                nombres.append(relacion['artist']['name'])
                    recoger(detalles.get('artist-relation-list', []))
                    for relacion in detalles.get('work-relation-list', []):
                        if 'work' in relacion:
                            obra = mb.get_work_by_id(relacion['work']['id'], includes=['artist-rels'])['work']
                            recoger(obra.get('artist-relation-list', []))
                    if nombres:
                        cambios['composer'] = list(dict.fromkeys(nombres))
                if cambios:
                    identificador = uuid.uuid4().hex
                    propuestas[identificador] = (archivo, archivo.stat().st_mtime_ns, cambios)
            except Exception:
                continue
        self._propuestas = propuestas
        return [{'id': clave, 'archivo': ruta.name, 'cambios': cambios}
                for clave, (ruta, _, cambios) in propuestas.items()]

    def guardar(self, ids):
        guardados = 0
        errores = []
        for clave in ids:
            if clave not in self._propuestas:
                continue
            archivo, fecha, cambios = self._propuestas[clave]
            destino = None
            try:
                if archivo.stat().st_mtime_ns != fecha:
                    raise ValueError('El archivo cambió desde la consulta.')
                carpeta = archivo.parent / 'LMedia_metadatos'
                carpeta.mkdir(exist_ok=True)
                destino = carpeta / archivo.name
                with destino.open('xb') as salida, archivo.open('rb') as entrada:
                    shutil.copyfileobj(entrada, salida)
                tags = EasyID3(destino)
                for campo, valor in cambios.items():
                    tags[campo] = valor
                tags.save()
                guardados += 1
                del self._propuestas[clave]
            except Exception as error:
                errores.append(f'{archivo.name}: {error}')
        return {'guardados': guardados, 'errores': errores}
