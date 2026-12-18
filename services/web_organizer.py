"""Procesamiento de medios desde la interfaz web."""

import os
import subprocess
import threading
from pathlib import Path

import imageio_ffmpeg

VIDEO = {'.mp4', '.mkv', '.webm', '.avi', '.mov'}
AUDIO = {'.mp3', '.wav', '.ogg', '.m4a', '.flac', '.aac', '.wma', '.opus'}


class OrganizadorWeb:
    def __init__(self):
        self._lock = threading.Lock()
        self._cancelar = threading.Event()
        self._estado = {"activo": False, "progreso": 0, "mensaje": "Listo"}
        self._proceso = None

    def estado(self):
        with self._lock:
            return dict(self._estado)

    def _actualizar(self, **datos):
        with self._lock:
            self._estado.update(datos)

    def iniciar(self, carpeta, fase):
        if not carpeta:
            raise ValueError('Selecciona una carpeta de medios.')
        carpeta = Path(carpeta).expanduser().resolve()
        if not carpeta.is_dir() or fase not in ('reparar', 'normalizar', 'convertir'):
            raise ValueError('Selecciona una carpeta y una operación válida.')
        extensiones = VIDEO if fase == 'reparar' else AUDIO if fase == 'normalizar' else VIDEO | AUDIO
        archivos = sorted(p for p in carpeta.iterdir() if p.is_file() and p.suffix.lower() in extensiones)
        with self._lock:
            if self._estado['activo']:
                raise RuntimeError('Ya hay una operación en curso.')
            self._cancelar.clear()
            self._estado = {"activo": True, "progreso": 0, "mensaje": "Preparando"}
        threading.Thread(target=self._procesar, args=(carpeta, fase, archivos), daemon=True).start()
        return self.estado()

    def cancelar(self):
        self._cancelar.set()
        with self._lock:
            if self._proceso and self._proceso.poll() is None:
                self._proceso.terminate()
        return self.estado()

    def _procesar(self, carpeta, fase, archivos):
        errores = 0
        try:
            salida = carpeta / ('LMedia_' + fase)
            salida.mkdir(exist_ok=True)
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
            for indice, origen in enumerate(archivos):
                if self._cancelar.is_set():
                    break
                extension = '.mp4' if fase == 'reparar' or (fase == 'convertir' and origen.suffix.lower() in VIDEO) else '.mp3'
                destino = salida / (origen.stem + extension)
                numero = 1
                while destino.exists():
                    destino = salida / f'{origen.stem} ({numero}){extension}'
                    numero += 1
                opciones = (['-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k'] if fase == 'reparar' else
                            ['-vn', '-af', 'loudnorm', '-c:a', 'libmp3lame', '-b:a', '192k'] if fase == 'normalizar' else
                            ['-c:v', 'libx264', '-c:a', 'aac'] if extension == '.mp4' else
                            ['-vn', '-c:a', 'libmp3lame', '-b:a', '192k'])
                self._actualizar(mensaje=origen.name, progreso=100 * indice / max(1, len(archivos)))
                with self._lock:
                    self._proceso = subprocess.Popen([ffmpeg, '-nostdin', '-n', '-i', str(origen), *opciones, str(destino)],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
                codigo = self._proceso.wait()
                with self._lock:
                    self._proceso = None
                if codigo:
                    errores += 1
                    if destino.exists():
                        destino.unlink()
            self._actualizar(progreso=100, mensaje='Cancelado' if self._cancelar.is_set() else f'Finalizado. Errores: {errores}. Carpeta: {salida}')
        except Exception as error:
            self._actualizar(mensaje=str(error))
        finally:
            self._actualizar(activo=False)
