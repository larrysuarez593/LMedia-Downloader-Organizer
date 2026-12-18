"""Estado de descargas para la interfaz web de escritorio."""

import os
import threading
import time
import uuid

import imageio_ffmpeg

from config.paths import CARPETA_VIDEOS
from services.history_store import cargar_historial, guardar_historial
from services.ytdlp_service import ytdlp_descargar, ytdlp_extraer_info


class DescargasWeb:
    def __init__(self):
        self._lock = threading.Lock()
        self._cancelar = threading.Event()
        self._estado = {"activo": False, "progreso": 0, "mensaje": "Listo"}

    def estado(self):
        with self._lock:
            return dict(self._estado)

    def _actualizar(self, **datos):
        with self._lock:
            self._estado.update(datos)

    def iniciar(self, url, tipo, carpeta):
        from urllib.parse import urlparse
        direccion = urlparse(url)
        if direccion.scheme not in ("http", "https") or not direccion.netloc:
            raise ValueError("Introduce un enlace HTTP o HTTPS válido.")
        if tipo not in ("video", "audio"):
            raise ValueError("Tipo de descarga inválido.")
        carpeta = os.path.abspath(carpeta or CARPETA_VIDEOS)
        os.makedirs(carpeta, exist_ok=True)
        with self._lock:
            if self._estado["activo"]:
                raise RuntimeError("Ya hay una descarga en curso.")
            self._cancelar.clear()
            self._estado = {"activo": True, "progreso": 0, "mensaje": "Preparando descarga"}
        threading.Thread(target=self._descargar, args=(url, tipo, carpeta), daemon=True).start()
        return self.estado()

    def cancelar(self):
        self._cancelar.set()
        return self.estado()

    def _descargar(self, url, tipo, carpeta):
        try:
            info = ytdlp_extraer_info(url, ["--no-playlist"], timeout=60)
            titulo = info.get("title") or "Descarga"
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
            def progreso(datos):
                if datos.get("status") == "downloading":
                    self._actualizar(progreso=datos.get("_pct_directo", 0), mensaje="Descargando")
            ytdlp_descargar(url, "bestaudio/best" if tipo == "audio" else "bestvideo+bestaudio/best",
                            os.path.join(carpeta, "%(title)s.%(ext)s"), progreso,
                            self._cancelar, ffmpeg_location=ffmpeg,
                            args_extra=["-x", "--audio-format", "mp3"] if tipo == "audio" else None)
            try:
                historial = cargar_historial()
            except FileNotFoundError:
                historial = []
            historial.insert(0, {"id": uuid.uuid4().hex, "tipo": tipo.upper(), "titulo": titulo,
                                 "fecha": time.strftime("%Y-%m-%d"), "url": url})
            guardar_historial(historial[:200])
            self._actualizar(progreso=100, mensaje="Descarga completada")
        except Exception as error:
            self._actualizar(mensaje="Cancelada" if self._cancelar.is_set() else str(error))
        finally:
            self._actualizar(activo=False)
