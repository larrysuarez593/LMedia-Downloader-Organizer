"""Ventana de escritorio para la interfaz web de LMedia."""

import os
import subprocess
import sys
import runpy

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "--yt-dlp":
    del sys.argv[1]
    runpy.run_module("yt_dlp", run_name="__main__")
    sys.exit()

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "--legacy":
    import centro_de_medios
    app = centro_de_medios.DescargadorApp(None)
    app.root.mainloop()
    sys.exit()

import webview

from config.paths import CARPETA_VIDEOS
from config.preferences import cargar_preferencias, guardar_preferencias
from services.history_store import cargar_historial
from services.web_downloads import DescargasWeb
from services.web_organizer import OrganizadorWeb
from services.web_metadata import MetadatosWeb
from services.web_extras import procesar_musica
from services.web_subtitles import buscar_subtitulos

BASE = os.path.dirname(os.path.abspath(__file__))


class API:
    def __init__(self):
        self.descargas = DescargasWeb()
        self.organizador = OrganizadorWeb()
        self.metadatos = MetadatosWeb()
        self.ventana = None

    def preferencias(self):
        try:
            datos = cargar_preferencias()
        except FileNotFoundError:
            datos = {}
        return {"carpeta_destino": datos.get("carpeta_destino", CARPETA_VIDEOS),
                "tema_web": datos.get("tema_web", "oscuro")}

    def guardar_ajustes(self, carpeta, tema):
        if not carpeta or tema not in ("oscuro", "claro"):
            raise ValueError("Preferencias inválidas.")
        try:
            datos = cargar_preferencias()
        except FileNotFoundError:
            datos = {}
        datos.update(carpeta_destino=carpeta, tema_web=tema)
        guardar_preferencias(datos)
        return self.preferencias()

    def destino(self):
        return self.preferencias()["carpeta_destino"]

    def elegir_carpeta(self):
        resultado = self.ventana.create_file_dialog(webview.FOLDER_DIALOG)
        return resultado[0] if resultado else None

    def iniciar(self, urls, carpeta, opciones):
        return self.descargas.iniciar_cola(urls, carpeta, opciones)

    def pausar(self):
        return self.descargas.pausar()

    def expandir_playlist(self, url):
        return self.descargas.expandir_playlist(url)

    def estado(self):
        return self.descargas.estado()

    def cancelar(self):
        return self.descargas.cancelar()

    def historial(self):
        try:
            return cargar_historial()
        except FileNotFoundError:
            return []

    def iniciar_organizacion(self, carpeta, fase):
        return self.organizador.iniciar(carpeta, fase)

    def estado_organizacion(self):
        return self.organizador.estado()

    def cancelar_organizacion(self):
        return self.organizador.cancelar()

    def buscar_subtitulos(self, carpeta):
        return buscar_subtitulos(carpeta)

    def procesar_musica(self, carpeta, operacion):
        return procesar_musica(carpeta, operacion)

    def consultar_metadatos(self, carpeta, tipo):
        return self.metadatos.consultar(carpeta, tipo)

    def guardar_metadatos(self, ids):
        return self.metadatos.guardar(ids)

    def abrir_organizador(self):
        comando = ([sys.executable, "--legacy"] if getattr(sys, "frozen", False)
                   else [sys.executable, os.path.join(BASE, "centro_de_medios.py")])
        subprocess.Popen(comando)


if __name__ == "__main__":
    api = API()
    api.ventana = webview.create_window("LMedia Downloader Organizer", os.path.join(BASE, "web", "index.html"),
                                        js_api=api, width=1100, height=760, min_size=(760, 540))
    webview.start()
