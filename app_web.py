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
from services import history_actions
from platform_support import abrir_con_aplicacion_sistema
from services.web_downloads import DescargasWeb
from services.web_organizer import OrganizadorWeb
from services.web_metadata import MetadatosWeb
from services.web_extras import procesar_musica
from services.web_subtitles import buscar_subtitulos
from services.organizer_tasks import TareasOrganizador

BASE = os.path.dirname(os.path.abspath(__file__))


class API:
    def __init__(self):
        self.descargas = DescargasWeb()
        self.organizador = OrganizadorWeb()
        self.metadatos = MetadatosWeb()
        self.tareas = TareasOrganizador()
        self.ventana = None

    def preferencias(self):
        try:
            datos = cargar_preferencias()
        except FileNotFoundError:
            datos = {}
        return {"carpeta_destino": datos.get("carpeta_destino", CARPETA_VIDEOS),
                "tema_web": datos.get("tema_web", "oscuro"),
                "idioma_actual": datos.get("idioma_actual", "es"),
                "idioma_subtitulos": datos.get("idioma_subtitulos", "es,en"),
                "calidad_web": datos.get("calidad_web", ""),
                "formato_web": datos.get("formato_web", "mp4"),
                "velocidad_web": datos.get("velocidad_web", 0)}

    def guardar_ajustes(self, carpeta, tema, opciones):
        if not carpeta or tema not in ("oscuro", "claro"):
            raise ValueError("Preferencias inválidas.")
        try:
            datos = cargar_preferencias()
        except FileNotFoundError:
            datos = {}
        if opciones.get('idioma_actual') not in ('es', 'en') or opciones.get('calidad_web') not in ('', '2160', '1440', '1080', '720'):
            raise ValueError('Preferencias inválidas.')
        if opciones.get('formato_web') not in ('mp4', 'mkv', 'webm') or opciones.get('velocidad_web') not in (0, 512000, 1048576, 2097152, 5242880, 10485760):
            raise ValueError('Preferencias inválidas.')
        if opciones.get('idioma_subtitulos') not in ('es,en', 'es', 'en', 'es,pt', 'en,es'):
            raise ValueError('Idioma de subtítulos inválido.')
        datos.update(carpeta_destino=carpeta, tema_web=tema, **opciones)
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
        return history_actions.registros_actuales()

    def quitar_historial(self, identificador):
        history_actions.eliminar_registro(identificador)

    def exportar_historial(self):
        ruta = self.ventana.create_file_dialog(webview.SAVE_DIALOG, save_filename="historial.json",
                                               file_types=("JSON (*.json)", "CSV (*.csv)"))
        if ruta:
            history_actions.exportar(ruta[0] if isinstance(ruta, (tuple, list)) else ruta)

    def importar_historial(self):
        rutas = self.ventana.create_file_dialog(webview.OPEN_DIALOG, allow_multiple=False,
                                                file_types=("Historial (*.json;*.csv)",))
        return history_actions.importar(rutas[0]) if rutas else 0

    def abrir_historial(self, identificador, carpeta=False):
        registro = next((r for r in self.historial() if r.get('id') == identificador), None)
        if not registro:
            raise ValueError('Registro no encontrado.')
        ruta = registro.get('carpeta') if carpeta else registro.get('ruta')
        if not ruta or not os.path.exists(ruta):
            raise ValueError('La ubicación de este archivo no está disponible.')
        abrir_con_aplicacion_sistema(ruta)

    def iniciar_organizacion(self, carpeta, fase):
        return self.organizador.iniciar(carpeta, fase)

    def estado_organizacion(self):
        return self.organizador.estado()

    def cancelar_organizacion(self):
        return self.organizador.cancelar()

    def iniciar_busqueda(self, carpeta, tipo):
        if tipo in ('pista_genero', 'compositores'):
            return self.tareas.iniciar(self.metadatos.consultar, carpeta, tipo)
        if tipo == 'subtitulos':
            return self.tareas.iniciar(buscar_subtitulos, carpeta)
        if tipo in ('caratulas', 'fechas', 'letras'):
            return self.tareas.iniciar(procesar_musica, carpeta, tipo)
        raise ValueError('Operación inválida.')

    def estado_busqueda(self):
        return self.tareas.estado()

    def cancelar_busqueda(self):
        return self.tareas.cancelar()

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
