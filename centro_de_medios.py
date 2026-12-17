import os
import re
import sys
import subprocess
import threading
import io
import time
import traceback
import urllib.request
import glob
import json
import uuid
import csv
import warnings
import ctypes
import datetime

APP_VERSION = "1.0.0"

# ttkbootstrap 2.0 renombró internamente algunos temas pero sigue aceptando
# los nombres clásicos (cyborg, flatly, superhero) por compatibilidad; esto
# silencia el aviso de que son nombres "legacy", sin afectar el funcionamiento.
warnings.filterwarnings("ignore", category=DeprecationWarning, module="ttkbootstrap")

try:
    import pystray
    from PIL import Image as PILImage
except Exception:
    pystray = None
    PILImage = None

try:
    import psutil
except Exception:
    psutil = None

try:
    from ttkbootstrap.tooltip import ToolTip
except Exception:
    class ToolTip:
        def __init__(self, widget, text="", **kwargs):
            self.widget = widget
            self.text = text

import av
import imageio_ffmpeg
import syncedlyrics
import musicbrainzngs
from mutagen.easyid3 import EasyID3
from mutagen.id3 import ID3, APIC, ID3NoHeaderError
from plyer import notification

import tkinter as tk
from tkinter import messagebox, filedialog
from PIL import Image, ImageTk
import ttkbootstrap as ttk
from ttkbootstrap.constants import *
from tkinterdnd2 import DND_TEXT, TkinterDnD

# Configuración de MusicBrainz
musicbrainzngs.set_useragent("CentroDeMedios_Organizador", "1.0")

# Sin esto, cualquier llamada de red (MusicBrainz, Cover Art Archive, etc.)
# puede quedarse esperando para siempre si el servidor no responde o la
# conexión se cae a medias. Con esto, tras 15s sin respuesta se lanza un
# error que el código ya captura, y el organizador sigue con el siguiente archivo.
import socket
socket.setdefaulttimeout(15)

EXTENSIONES_CONVERTIBLES = ('.mp4', '.mkv', '.webm', '.avi', '.mov')
CODECS_AUDIO_COMPATIBLES = {'aac', 'mp3'}
EXTENSIONES_AUDIO_CONVERTIBLES = ('.wav', '.ogg', '.m4a', '.flac', '.aac', '.wma', '.opus')

def detectar_modo_windows():
    """Detecta el tema del sistema en Windows o GNOME; oscuro como alternativa."""
    if os.name == "nt":
        try:
            import winreg
            clave = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
            )
            valor, _ = winreg.QueryValueEx(clave, "AppsUseLightTheme")
            winreg.CloseKey(clave)
            return "claro" if valor else "oscuro"
        except Exception:
            return "oscuro"
    try:
        resultado = subprocess.run(
            ["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
            capture_output=True, text=True, timeout=2
        )
        return "claro" if "prefer-light" in resultado.stdout else "oscuro"
    except Exception:
        return "oscuro"


def abrir_con_aplicacion_sistema(ruta):
    """Abre un archivo o carpeta con la aplicación predeterminada del sistema."""
    if os.name == "nt":
        os.startfile(ruta)
    else:
        subprocess.Popen(["xdg-open", os.path.abspath(ruta)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def ruta_recurso(rel_path):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel_path)

CARPETA_VIDEOS = os.path.join(os.path.expanduser("~"), "Videos")
ARCHIVO_HISTORIAL = os.path.join(os.path.expanduser("~"), ".lmedia_downloaders_historial.json")
ARCHIVO_CONFIG = os.path.join(os.path.expanduser("~"), ".lmedia_downloaders_config.json")
ARCHIVO_LOG = os.path.join(os.path.expanduser("~"), ".lmedia_downloaders.log")

TEMAS = {
    "Oscuro": {
        "BG": "#0e0e14",
        "CARD_BG": "#191926",
        "CARD_BORDER": "#26263a",
        "INPUT_BG": "#1e1e2c",
        "TEXT_MAIN": "#f2f2f7",
        "TEXT_MUTED": "#8b8b9e",
        "ACCENT": "#7c5cff",
        "ACCENT_HOVER": "#6a48f0"
    },
    "Claro": {
        "BG": "#f4f4f5",
        "CARD_BG": "#ffffff",
        "CARD_BORDER": "#e4e4e7",
        "INPUT_BG": "#fafafa",
        "TEXT_MAIN": "#18181b",
        "TEXT_MUTED": "#71717a",
        "ACCENT": "#2563eb",
        "ACCENT_HOVER": "#1d4ed8"
    },
    "Océano Profundo": {
        "BG": "#0a0f1d",
        "CARD_BG": "#101726",
        "CARD_BORDER": "#1e293b",
        "INPUT_BG": "#070b14",
        "TEXT_MAIN": "#f8fafc",
        "TEXT_MUTED": "#64748b",
        "ACCENT": "#0284c7",
        "ACCENT_HOVER": "#0369a1"
    },
    "Automático (Sistema)": {
        "BG": None, "CARD_BG": None, "CARD_BORDER": None, "INPUT_BG": None,
        "TEXT_MAIN": None, "TEXT_MUTED": None, "ACCENT": None, "ACCENT_HOVER": None
    }
}

# Tema base real de ttkbootstrap que sostiene cada uno de tus temas.
# Esto es lo que hace que botones, checks, combos y barras de progreso
# (todo lo que usa bootstyle=...) cambien de verdad, no solo los labels.
TTKB_BASE_THEME = {
    "Oscuro": "cyborg",
    "Claro": "flatly",
    "Océano Profundo": "superhero",
}

I18N = {
    "es": {
        "Descargas": "Descargas", "Organizador y Metadatos": "Organizador y Metadatos",
        "Historial": "Historial", "Ajustes": "Ajustes", "Apariencia": "Apariencia", "Tema": "Tema",
        "Preferencias generales": "Preferencias generales",
        "Carpeta de destino": "Carpeta de destino", "Cambiar": "Cambiar",
        "Límite de velocidad": "Límite de velocidad", "Idioma de subtítulos": "Idioma de subtítulos",
        "Calidad por defecto": "Calidad por defecto", "Formato por defecto": "Formato por defecto",
        "Idioma de interfaz": "Idioma de interfaz", "Guardar configuración": "Guardar configuración",
        "Configuración": "Configuración", "yt-dlp": "yt-dlp",
        "Buscar actualización": "Buscar actualización", "Exportar historial": "Exportar historial",
        "Importar historial": "Importar historial", "Sin conexión": "Sin conexión",
        "Conectado": "Conectado", "Automático": "Automático",
        "Pega el enlace del video para comenzar": "Pega el enlace del video para comenzar",
        "Nueva descarga": "Nueva descarga", "Enlace(s) del video — uno por línea": "Enlace(s) del video — uno por línea",
        "Agregar a la cola": "Agregar a la cola", "Cola de descarga": "Cola de descarga",
        "Subir": "Subir", "Bajar": "Bajar", "Quitar": "Quitar", "Vaciar": "Vaciar",
        "Descargar Video": "Descargar Video", "Descargar Audio": "Descargar Audio", "Cancelar": "Cancelar",
        "⬇ Descargar Video": "⬇ Descargar Video", "⬇ Descargar Audio": "⬇ Descargar Audio", "✕ Cancelar": "✕ Cancelar",
        "Limpiar historial": "Limpiar historial", "Historial de sesión": "Historial de sesión",
        "Nombre del video": "Nombre del video", "Tipo": "Tipo", "Abrir archivo": "Abrir archivo",
        "Abrir carpeta contenedora": "Abrir carpeta contenedora", "Eliminar del historial": "Eliminar del historial",
        "Eliminar archivo del disco": "Eliminar archivo del disco",
        "ES": "ES", "EN": "EN", "Español": "Español", "English": "English",
    },
    "en": {
        "Descargas": "Downloads", "Organizador y Metadatos": "Organizer & Metadata",
        "Historial": "History", "Ajustes": "Settings", "Apariencia": "Appearance", "Tema": "Theme",
        "Preferencias generales": "General preferences",
        "Carpeta de destino": "Destination folder", "Cambiar": "Change",
        "Límite de velocidad": "Download speed limit", "Idioma de subtítulos": "Subtitle language",
        "Calidad por defecto": "Default quality", "Formato por defecto": "Default format",
        "Idioma de interfaz": "Interface language", "Guardar configuración": "Save settings",
        "Configuración": "Settings", "yt-dlp": "yt-dlp",
        "Buscar actualización": "Check for updates", "Exportar historial": "Export history",
        "Importar historial": "Import history", "Sin conexión": "Offline",
        "Conectado": "Online", "Automático": "Automatic",
        "Pega el enlace del video para comenzar": "Paste the video link to begin",
        "Nueva descarga": "New download", "Enlace(s) del video — uno por línea": "Video link(s), one per line",
        "Agregar a la cola": "Add to queue", "Cola de descarga": "Download queue",
        "Subir": "Move up", "Bajar": "Move down", "Quitar": "Remove", "Vaciar": "Clear",
        "Descargar Video": "Download Video", "Descargar Audio": "Download Audio", "Cancelar": "Cancel",
        "⬇ Descargar Video": "⬇ Download Video", "⬇ Descargar Audio": "⬇ Download Audio", "✕ Cancelar": "✕ Cancel",
        "Limpiar historial": "Clear history", "Historial de sesión": "Session history",
        "Nombre del video": "Video name", "Tipo": "Type", "Abrir archivo": "Open file",
        "Abrir carpeta contenedora": "Open containing folder", "Eliminar del historial": "Remove from history",
        "Eliminar archivo del disco": "Delete file from disk",
        "ES": "ES", "EN": "EN", "Español": "Spanish", "English": "English",
    }
}


LIMITE_LOG_BYTES = 2 * 1024 * 1024  # 2 MB

def registrar_error(contexto, excepcion):
    try:
        if os.path.exists(ARCHIVO_LOG) and os.path.getsize(ARCHIVO_LOG) > LIMITE_LOG_BYTES:
            with open(ARCHIVO_LOG, "r", encoding="utf-8", errors="ignore") as archivo:
                lineas = archivo.readlines()
            with open(ARCHIVO_LOG, "w", encoding="utf-8") as archivo:
                archivo.writelines(lineas[-500:])
        with open(ARCHIVO_LOG, "a", encoding="utf-8") as archivo:
            archivo.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {contexto}: {excepcion}\n")
    except Exception:
        pass


def manejador_excepciones_no_capturadas(tipo, valor, tb):
    """Atrapa cualquier error que se escape del resto del código para que
    la app no se cierre de golpe sin dejar rastro."""
    if issubclass(tipo, KeyboardInterrupt):
        sys.__excepthook__(tipo, valor, tb)
        return
    detalle = "".join(traceback.format_exception(tipo, valor, tb))
    registrar_error("EXCEPCION_NO_CAPTURADA", detalle)
    try:
        messagebox.showerror(
            "Error inesperado",
            "Ocurrió un error inesperado y se guardó en el archivo de log.\n\n"
            f"{tipo.__name__}: {valor}\n\n"
            "La aplicación intentará seguir funcionando."
        )
    except Exception:
        pass


sys.excepthook = manejador_excepciones_no_capturadas


def ya_hay_una_instancia_en_ejecucion():
    """Usa un mutex con nombre único de Windows para detectar si la app
    ya está abierta en otra ventana."""
    try:
        mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "CentroDeMedios_Organizador_Mutex")
        ERROR_ALREADY_EXISTS = 183
        return ctypes.windll.kernel32.GetLastError() == ERROR_ALREADY_EXISTS
    except Exception:
        return False


# --------------------------------------------------------------------------
# Integración con yt-dlp.exe (en vez de la librería yt_dlp importada en Python)
# --------------------------------------------------------------------------

# Usa yt-dlp del mismo entorno Python en ambos sistemas.
YTDLP_CMD = [sys.executable, "-m", "yt_dlp"]

_FLAGS_SIN_VENTANA = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

_PATRON_PROGRESO_YTDLP = re.compile(
    r'\[download\]\s+(\d{1,3}(?:\.\d)?)%\s+of\s+~?([\d.]+\w+)(?:\s+at\s+([\d.]+\w+/s|Unknown speed))?(?:\s+ETA\s+([\d:]+|Unknown))?'
)


def ytdlp_version():
    """Devuelve la versión del yt-dlp.exe detectado en el sistema, o None si no se encuentra."""
    try:
        resultado = subprocess.run(
            YTDLP_CMD + ["--version"],
            capture_output=True, text=True, timeout=15, creationflags=_FLAGS_SIN_VENTANA
        )
        return resultado.stdout.strip() if resultado.returncode == 0 else None
    except Exception:
        return None


def ytdlp_extraer_info(url, args_extra=None, timeout=30):
    """Reemplaza YoutubeDL({...}).extract_info(url, download=False).
    Devuelve el mismo tipo de diccionario (title, thumbnail, uploader, duration, _type, etc.)
    que ya usa el resto del programa, porque --dump-single-json serializa el mismo info_dict interno."""
    cmd = YTDLP_CMD + ["--dump-single-json", "--no-warnings", "--skip-download"]
    if args_extra:
        cmd += args_extra
    cmd.append(url)
    resultado = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore",
        timeout=timeout, creationflags=_FLAGS_SIN_VENTANA, stdin=subprocess.DEVNULL
    )
    if resultado.returncode != 0:
        raise RuntimeError(resultado.stderr.strip() or "yt-dlp no pudo obtener información del enlace.")
    return json.loads(resultado.stdout)


def ytdlp_descargar(url, formato, outtmpl, hook_progreso=None, cancelar_evento=None,
                     ffmpeg_location=None, ratelimit=None, args_extra=None, on_pid=None):
    """Reemplaza YoutubeDL(ydl_opts).extract_info(url, download=True).
    Lanza yt-dlp.exe como subproceso, parsea su salida línea por línea para simular
    los progress_hooks originales, y respeta la cancelación desde la UI."""
    cmd = [
        *YTDLP_CMD, "--newline", "--no-warnings", "--no-color",
        "-f", formato, "-o", outtmpl,
        "--retries", "5", "--fragment-retries", "5", "--socket-timeout", "15",
        "--no-playlist",
    ]
    if ffmpeg_location:
        cmd += ["--ffmpeg-location", ffmpeg_location]
    if ratelimit:
        cmd += ["-r", str(int(ratelimit))]
    if args_extra:
        cmd += args_extra
    cmd.append(url)

    proceso = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="ignore", bufsize=1,
        creationflags=_FLAGS_SIN_VENTANA, stdin=subprocess.DEVNULL
    )
    if on_pid:
        try:
            on_pid(proceso.pid)
        except Exception:
            pass

    salida_completa = []
    try:
        for linea in proceso.stdout:
            salida_completa.append(linea)

            if cancelar_evento is not None and cancelar_evento.is_set():
                proceso.kill()
                proceso.wait()
                raise Exception("CANCELADO_POR_USUARIO")

            if hook_progreso is None:
                continue

            m = _PATRON_PROGRESO_YTDLP.search(linea)
            if m:
                pct_str, total_str, velocidad_str, eta_str = m.groups()
                hook_progreso({
                    'status': 'downloading',
                    '_pct_directo': float(pct_str),
                    '_velocidad_str': velocidad_str,
                    '_eta_str': eta_str,
                })
            elif '[download] 100%' in linea or 'has already been downloaded' in linea:
                hook_progreso({'status': 'finished', 'info_dict': {}})
    finally:
        proceso.wait()

    if proceso.returncode != 0:
        raise RuntimeError("".join(salida_completa[-15:]) or f"yt-dlp terminó con código {proceso.returncode}")


class VentanaDnD(ttk.Window, TkinterDnD.DnDWrapper):
    def __init__(self, *args, **kwargs):
        ttk.Window.__init__(self, *args, **kwargs)
        self.TkdndVersion = TkinterDnD._require(self)


class DescargadorApp:
    def __init__(self, root):
        self.root = VentanaDnD(title="Centro de Medios", themename="superhero")
        self.root.geometry("1240x760")
        self.root.minsize(1000, 650)
        self.root.withdraw()
        try:
            self.root.state('zoomed')
        except Exception:
            pass
        self.root.report_callback_exception = lambda t, v, tb: manejador_excepciones_no_capturadas(t, v, tb)

        try:
            ruta_icono = ruta_recurso("icono.ico")
            self.root.iconbitmap(ruta_icono)
        except Exception:
            pass

        self.panel_abierto = False
        self.historial_completo = []
        self.cola_pendiente = []
        self.tema_actual = "Automático (Sistema)"
        self.idioma_actual = "es"
        self.idioma_subtitulos = "es,en"
        self._tray_icon = None
        self.ultimo_titulo = "Desconocido"
        self.cancelar_descarga = threading.Event()
        self.pausar_descarga = threading.Event()
        self._proceso_pid_actual = None
        self.cancelar_organizador = threading.Event()
        self.carpeta_destino = CARPETA_VIDEOS
        self.siempre_visible = False
        self.modo_compacto = False
        self._cargar_configuracion()

        self._mostrar_splash()

    def _cargar_configuracion(self):
        if not os.path.exists(ARCHIVO_CONFIG):
            return
        try:
            with open(ARCHIVO_CONFIG, "r", encoding="utf-8") as archivo:
                cfg = json.load(archivo)
            self.carpeta_destino = cfg.get("carpeta_destino", self.carpeta_destino)
            self.tema_actual = cfg.get("tema_actual", self.tema_actual)
            self.idioma_actual = cfg.get("idioma_actual", self.idioma_actual)
            self.idioma_subtitulos = cfg.get("idioma_subtitulos", self.idioma_subtitulos)
            self._calidad_guardada = cfg.get("calidad")
            self._formato_guardado = cfg.get("formato")
            self._velocidad_guardada = cfg.get("velocidad")
        except Exception:
            pass

    def _guardar_configuracion(self):
        try:
            cfg = {
                "carpeta_destino": self.carpeta_destino,
                "tema_actual": self.tema_actual,
                "idioma_actual": self.idioma_actual,
                "idioma_subtitulos": self.idioma_subtitulos,
                "calidad": self.combo_calidad_ajustes.get() if hasattr(self, "combo_calidad_ajustes") else getattr(self, "_calidad_guardada", None),
                "formato": self.combo_formato_ajustes.get() if hasattr(self, "combo_formato_ajustes") else getattr(self, "_formato_guardado", None),
                "velocidad": self.combo_velocidad.get() if hasattr(self, "combo_velocidad") else getattr(self, "_velocidad_guardada", None),
            }
            with open(ARCHIVO_CONFIG, "w", encoding="utf-8") as archivo:
                json.dump(cfg, archivo, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _mostrar_splash(self):
        splash = tk.Toplevel(self.root)
        splash.overrideredirect(True)
        splash.configure(bg="#0e0e14")

        ancho, alto = 380, 220
        x = (splash.winfo_screenwidth() // 2) - (ancho // 2)
        y = (splash.winfo_screenheight() // 2) - (alto // 2)
        splash.geometry(f"{ancho}x{alto}+{x}+{y}")

        tk.Label(splash, text="⬇", font=("Segoe UI", 40), bg="#0e0e14", fg="#7c5cff").pack(pady=(30, 6))
        tk.Label(splash, text="Centro de Medios", font=("Segoe UI", 14, "bold"),
                  bg="#0e0e14", fg="#f2f2f7").pack()
        tk.Label(splash, text="Cargando entorno...", font=("Segoe UI", 9),
                  bg="#0e0e14", fg="#8b8b9e").pack(pady=(10, 0))

        barra_splash = ttk.Progressbar(splash, mode="indeterminate", length=260, bootstyle="primary-striped")
        barra_splash.pack(pady=20)
        barra_splash.start(12)

        self.root.after(1800, lambda: self._cerrar_splash(splash))

    def _cerrar_splash(self, splash):
        splash.destroy()
        self.root.deiconify()

        self._construir_interfaz()
        self.aplicar_tema(self.tema_actual)
        self._instalar_atajos()
        self._configurar_tray()
        self._actualizar_indicador_conexion()
        self.root.after(3000, self._vigilar_modo_windows)
        self.root.after(600, self.verificar_portapapeles)
        self.root.after(400, self._verificar_dependencias)
        threading.Thread(target=lambda: self.actualizar_yt_dlp(manual=False), daemon=True).start()

    def _verificar_dependencias(self):
        faltantes = []
        try:
            ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
            if not ffmpeg_bin or not os.path.exists(ffmpeg_bin):
                faltantes.append("ffmpeg")
        except Exception:
            faltantes.append("ffmpeg")

        if not ytdlp_version():
            faltantes.append("yt-dlp")

        if faltantes:
            messagebox.showwarning(
                "Dependencias incompletas",
                "No se encontraron algunos componentes necesarios:\n\n" +
                "\n".join(f"• {f}" for f in faltantes) +
                "\n\nAlgunas funciones (descargas, conversión de audio) podrían fallar."
            )

    def aplicar_tema(self, nombre_tema):
        if nombre_tema not in TEMAS:
            nombre_tema = "Automático (Sistema)"

        if nombre_tema == "Automático (Sistema)":
            nombre_tema_real = "Oscuro" if detectar_modo_windows() == "oscuro" else "Claro"
            t = TEMAS[nombre_tema_real]
        else:
            nombre_tema_real = nombre_tema
            t = TEMAS[nombre_tema]

        self.tema_actual = nombre_tema
        style = self.root.style

        # Cambia el tema base de ttkbootstrap (botones, checks, combos,
        # radiobuttons, progressbars con bootstyle=...) antes de aplicar
        # tus colores personalizados encima.
        base_ttkb = TTKB_BASE_THEME.get(nombre_tema_real, "superhero")
        try:
            style.theme_use(base_ttkb)
        except Exception:
            pass

        # theme_use() reconstruye todos los estilos desde cero, así que
        # hay que reaplicar el layout oculto del notebook cada vez.
        try:
            style.layout('Hidden.TNotebook', [('Notebook.client', {'sticky': 'nswe'})])
            style.layout('Hidden.TNotebook.Tab', [])
            style.configure('Hidden.TNotebook', borderwidth=0, tabmargins=0)
        except Exception:
            pass

        self.root.configure(bg=t["BG"])

        # Paleta general
        style.configure("App.TFrame", background=t["BG"])
        style.configure("Card.TFrame", background=t["CARD_BG"])
        style.configure("Sidebar.TFrame", background=t["CARD_BG"])
        style.configure("Panel.TFrame", background=t["CARD_BG"])
        style.configure("Quick.TFrame", background=t["INPUT_BG"])
        style.configure("Hero.TLabelframe", background=t["CARD_BG"], bordercolor=t["CARD_BORDER"], relief="solid")
        style.configure("Hero.TLabelframe.Label", background=t["CARD_BG"], foreground=t["TEXT_MAIN"], font=("Segoe UI", 11, "bold"))
        style.configure("Card.TLabelframe", background=t["CARD_BG"], bordercolor=t["CARD_BORDER"], relief="solid")
        style.configure("Card.TLabelframe.Label", background=t["CARD_BG"], foreground=t["TEXT_MAIN"], font=("Segoe UI", 10, "bold"))

        style.configure("Title.TLabel", background=t["BG"], foreground=t["TEXT_MAIN"], font=("Segoe UI", 18, "bold"))
        style.configure("Subtitle.TLabel", background=t["BG"], foreground=t["TEXT_MUTED"], font=("Segoe UI", 9))
        style.configure("Card.TLabel", background=t["CARD_BG"], foreground=t["TEXT_MAIN"], font=("Segoe UI", 9))
        style.configure("Status.TLabel", background=t["BG"], foreground=t["TEXT_MUTED"], font=("Segoe UI", 9))
        style.configure("SidebarTitle.TLabel", background=t["CARD_BG"], foreground=t["TEXT_MAIN"], font=("Segoe UI", 11, "bold"))
        style.configure("SidebarSection.TLabel", background=t["CARD_BG"], foreground=t["TEXT_MUTED"], font=("Segoe UI", 8, "bold"))
        style.configure("Context.TLabel", background=t["CARD_BG"], foreground=t["TEXT_MAIN"], font=("Segoe UI", 9))
        style.configure("ContextMuted.TLabel", background=t["CARD_BG"], foreground=t["TEXT_MUTED"], font=("Segoe UI", 8))
        style.configure("Console.TLabel", background=t["INPUT_BG"], foreground=t["ACCENT"], font=("Consolas", 8))

        # Botones de la nueva navegación
        style.configure("Sidebar.TButton", background=t["CARD_BG"], foreground=t["TEXT_MAIN"], borderwidth=0, padding=(14, 11), font=("Segoe UI", 10))
        style.map("Sidebar.TButton", background=[("active", t["INPUT_BG"]), ("pressed", t["INPUT_BG"])], foreground=[("active", t["ACCENT"])])
        style.configure("SidebarActive.TButton", background=t["INPUT_BG"], foreground=t["ACCENT"], borderwidth=0, padding=(14, 11), font=("Segoe UI", 10, "bold"))
        style.map("SidebarActive.TButton", background=[("active", t["INPUT_BG"])], foreground=[("active", t["ACCENT"])])

        style.configure("Hero.TButton", font=("Segoe UI", 10, "bold"), padding=(16, 10), foreground="#ffffff", background=t["ACCENT"], borderwidth=0)
        style.map("Hero.TButton", background=[("active", t["ACCENT_HOVER"])])
        style.configure("Ghost.TButton", font=("Segoe UI", 9), padding=(12, 8), background=t["INPUT_BG"], foreground=t["TEXT_MAIN"], borderwidth=0)
        style.map("Ghost.TButton", background=[("active", t["CARD_BORDER"])])

        # Treeviews y entradas
        style.configure("Treeview", background=t["INPUT_BG"], fieldbackground=t["INPUT_BG"], foreground=t["TEXT_MAIN"], rowheight=34, borderwidth=0, font=("Segoe UI", 9))
        style.map("Treeview", background=[("selected", t["ACCENT"])], foreground=[("selected", "#ffffff")])
        style.configure("Treeview.Heading", background=t["CARD_BORDER"], foreground=t["TEXT_MAIN"], font=("Segoe UI", 9, "bold"), relief="flat")
        style.configure("TEntry", fieldbackground=t["INPUT_BG"], foreground=t["TEXT_MAIN"], bordercolor=t["CARD_BORDER"])

        # Ya no hace falta porque el layout ahora se define una sola vez, de forma directa, al crear el notebook

        # Actualizar elementos tk.Text / tk.Entry que no usan ttk.Style.
        for widget_name in ("entry_url",):
            widget = getattr(self, widget_name, None)
            if widget is not None:
                try:
                    widget.configure(bg=t["INPUT_BG"], fg=t["TEXT_MAIN"], insertbackground=t["TEXT_MAIN"], relief="flat", highlightthickness=1, highlightbackground=t["CARD_BORDER"], highlightcolor=t["ACCENT"])
                except Exception:
                    pass
        if hasattr(self, "txt_consola"):
            try:
                self.txt_consola.configure(bg=t["INPUT_BG"], fg=t["ACCENT"], insertbackground=t["ACCENT"])
            except Exception:
                pass
        if hasattr(self, "txt_contexto_log"):
            try:
                self.txt_contexto_log.configure(bg=t["INPUT_BG"], fg=t["ACCENT"])
            except Exception:
                pass

        # Estado de la navegación lateral.
        if hasattr(self, "sidebar_buttons"):
            for nombre, boton in self.sidebar_buttons.items():
                boton.configure(style="SidebarActive.TButton" if nombre == getattr(self, "pagina_actual", "Descargas") else "Sidebar.TButton")

        # Actualizar tarjetas de temas del panel derecho.
        for nombre, elementos in getattr(self, "theme_cards", {}).items():
            try:
                card, swatch, label = elementos
                colores = TEMAS[nombre]
                card.configure(bg=t["CARD_BG"], highlightbackground=t["CARD_BORDER"])
                swatch.configure(bg=colores["CARD_BG"] if nombre != "Claro" else "#f4f4f5")
                label.configure(bg=t["CARD_BG"], fg=t["TEXT_MAIN"])
            except Exception:
                pass

        try:
            self._guardar_configuracion()
        except Exception:
            pass

    # -------------------------------------------------------------
    # INTERFAZ CON PESTAÑAS (DESCARGADOR Y ORGANIZADOR)
    # -------------------------------------------------------------
    def _construir_interfaz(self):
        self.contenedor_principal = ttk.Frame(self.root, style="App.TFrame")
        self.contenedor_principal.pack(fill="both", expand=True)
        self.contenedor_principal.rowconfigure(0, weight=1)
        self.contenedor_principal.columnconfigure(1, weight=1)

        # ---------------------------------------------------------
        # BARRA LATERAL
        # ---------------------------------------------------------
        self.sidebar = ttk.Frame(self.contenedor_principal, style="Sidebar.TFrame", width=225, padding=(18, 18))
        self.sidebar.grid(row=0, column=0, sticky="ns")
        self.sidebar.grid_propagate(False)

        ttk.Label(self.sidebar, text="Navigation & Quick Access", style="SidebarTitle.TLabel").pack(anchor="w", pady=(0, 18))
        ttk.Label(self.sidebar, text="CENTRO DE MEDIOS", style="SidebarSection.TLabel").pack(anchor="w", pady=(0, 7))

        self.sidebar_buttons = {}
        opciones = [
            ("Dashboard", "⌂", "Descargas"),
            ("Descargas", "⇩", "Descargas"),
            ("Organizador", "▱", "Organizador y Metadatos"),
            ("Historial", "▤", "Historial"),
            ("Ajustes", "⚙", "Ajustes"),
        ]
        for texto, icono, pagina in opciones:
            boton = ttk.Button(self.sidebar, text=f"{icono}  {texto}", command=lambda p=pagina: self._seleccionar_pagina(p), style="Sidebar.TButton", cursor="hand2")
            boton.pack(fill="x", pady=3)
            self.sidebar_buttons[texto] = boton

        ttk.Separator(self.sidebar).pack(fill="x", pady=18)
        ttk.Label(self.sidebar, text="QUICK STATUS", style="SidebarSection.TLabel").pack(anchor="w", pady=(0, 7))

        self.quick_status = ttk.Frame(self.sidebar, style="Quick.TFrame", padding=12)
        self.quick_status.pack(fill="x", pady=(0, 8))
        self.lbl_quick_conexion = ttk.Label(self.quick_status, text="● Conectando...", style="Context.TLabel")
        self.lbl_quick_conexion.pack(anchor="w")
        self.lbl_quick_app = ttk.Label(self.quick_status, text="Centro de Medios", style="ContextMuted.TLabel")
        self.lbl_quick_app.pack(anchor="w", pady=(3, 10))
        self.lbl_quick_tarea = ttk.Label(self.quick_status, text="Listo para descargar", style="Context.TLabel", wraplength=175)
        self.lbl_quick_tarea.pack(anchor="w")
        self.progress_quick = ttk.Progressbar(self.quick_status, maximum=100, value=0, bootstyle="info")
        self.progress_quick.pack(fill="x", pady=(10, 0))

        # ---------------------------------------------------------
        # ÁREA PRINCIPAL
        # ---------------------------------------------------------
        self.area_principal = ttk.Frame(self.contenedor_principal, style="App.TFrame", padding=(18, 14, 18, 0))
        self.area_principal.grid(row=0, column=1, sticky="nsew")
        self.area_principal.rowconfigure(1, weight=1)
        self.area_principal.columnconfigure(0, weight=1)

        self.header = ttk.Frame(self.area_principal, style="App.TFrame")
        self.header.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.header.columnconfigure(0, weight=1)

        frm_header_izq = ttk.Frame(self.header, style="App.TFrame")
        frm_header_izq.grid(row=0, column=0, sticky="w")
        ttk.Label(frm_header_izq, text="Centro de Control de Medios", style="Title.TLabel").pack(anchor="w")
        self.lbl_contador_header = ttk.Label(frm_header_izq, text="0 Vídeos • 0 Audios hoy", style="Subtitle.TLabel")
        self.lbl_contador_header.pack(anchor="w", pady=(2, 0))

        frm_header_der = ttk.Frame(self.header, style="App.TFrame")
        frm_header_der.grid(row=0, column=1, sticky="e")
        self.lbl_conexion = ttk.Label(frm_header_der, text="● Conectando...", style="Subtitle.TLabel")
        self.lbl_conexion.pack(side="left", padx=(0, 10))
        self.btn_siempre_visible = ttk.Button(frm_header_der, text="📌 Siempre visible", command=self.alternar_siempre_visible, bootstyle="secondary-outline", cursor="hand2")
        self.btn_siempre_visible.pack(side="left", padx=(0, 6))
        self.btn_compacto = ttk.Button(frm_header_der, text="▣ Modo compacto", command=self.alternar_modo_compacto, bootstyle="secondary-outline", cursor="hand2")
        self.btn_compacto.pack(side="left")

        # Notebook de páginas sin pestañas visibles.
        style_notebook = self.root.style
        style_notebook.layout('Hidden.TNotebook', [('Notebook.client', {'sticky': 'nswe'})])
        style_notebook.layout('Hidden.TNotebook.Tab', [])
        style_notebook.configure('Hidden.TNotebook', borderwidth=0, tabmargins=0)

        self.notebook = ttk.Notebook(self.area_principal, style="Hidden.TNotebook")
        self.notebook.grid(row=1, column=0, sticky="nsew")

        self.tab_descargar = ttk.Frame(self.notebook, padding=2, style="App.TFrame")
        self.tab_organizar = ttk.Frame(self.notebook, padding=10, style="App.TFrame")
        self.tab_historial = ttk.Frame(self.notebook, padding=10, style="App.TFrame")
        self.tab_ajustes = ttk.Frame(self.notebook, padding=10, style="App.TFrame")

        self.notebook.add(self.tab_descargar, text=" ⬇ Descargas ")
        self.notebook.add(self.tab_organizar, text=" 🎵 Organizador y Metadatos ")
        self.notebook.add(self.tab_historial, text=" 📁 Historial ")
        self.notebook.add(self.tab_ajustes, text=" ⚙ Ajustes ")

        # ---------------------------------------------------------
        # DASHBOARD / DESCARGAS
        # ---------------------------------------------------------
        self.tab_descargar.columnconfigure(0, weight=3, uniform="dash")
        self.tab_descargar.columnconfigure(1, weight=2, uniform="dash")
        self.tab_descargar.rowconfigure(1, weight=1)

        self.lbl_subtitulo = ttk.Label(self.tab_descargar, text="Pega el enlace del video o selecciona una tarea para comenzar", style="Subtitle.TLabel")
        self.lbl_subtitulo.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))

        # Columna central
        columna_central = ttk.Frame(self.tab_descargar, style="App.TFrame")
        columna_central.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        columna_central.rowconfigure(1, weight=1)
        columna_central.columnconfigure(0, weight=1)

        self.card_frm = ttk.Labelframe(columna_central, text="  Descargar de Enlace  ", padding=14, style="Hero.TLabelframe")
        self.card_frm.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        self.tipo_descarga = ttk.StringVar(value="video")
        self.incluir_subtitulos = ttk.BooleanVar(value=False)

        ttk.Label(self.card_frm, text="Pega el enlace del video o selecciona el tipo de archivo", style="Card.TLabel", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 8))

        frm_opciones = ttk.Frame(self.card_frm, style="Card.TFrame")
        frm_opciones.pack(fill="x", pady=(0, 8))
        ttk.Radiobutton(frm_opciones, text="🎬 Video", variable=self.tipo_descarga, value="video", bootstyle="primary-toolbutton", command=lambda: self._toggle_calidad()).pack(side="left", padx=(0, 6))
        ttk.Radiobutton(frm_opciones, text="🎵 Audio", variable=self.tipo_descarga, value="audio", bootstyle="primary-toolbutton", command=lambda: self._toggle_calidad()).pack(side="left")

        frm_url = ttk.Frame(self.card_frm, style="Card.TFrame")
        frm_url.pack(fill="x", pady=(0, 4))
        self.entry_url = tk.Text(frm_url, font=("Segoe UI", 10), height=1, wrap="none", padx=12, pady=8)
        self.entry_url.pack(side="left", fill="x", expand=True)
        self.entry_url.bind("<FocusOut>", lambda e: self.mostrar_previsualizacion())
        self.entry_url.bind("<KeyRelease>", self._al_teclear_url)
        self.entry_url.drop_target_register(DND_TEXT)
        self.entry_url.dnd_bind('<<Drop>>', self.al_soltar_enlace)
        ttk.Button(frm_url, text="📋", command=self._atajo_pegar, bootstyle="secondary-outline", cursor="hand2", width=3).pack(side="left", padx=(6, 0))

        self.lbl_contador_urls = ttk.Label(self.card_frm, text="", style="Card.TLabel", font=("Segoe UI", 7))
        self.lbl_contador_urls.pack(anchor="w", pady=(0, 6))

        self.frm_miniaturas = ttk.Frame(self.card_frm, style="Card.TFrame")
        self.frm_miniaturas.pack(fill="x", pady=(0, 6))
        self.imagenes_miniatura = []

        frm_acciones = ttk.Frame(self.card_frm, style="Card.TFrame")
        frm_acciones.pack(fill="x", pady=(0, 7))
        self.btn_agregar_cola = ttk.Button(frm_acciones, text="＋ Agregar a la cola", command=self._agregar_a_cola, bootstyle="info-outline", cursor="hand2", state="disabled")
        self.btn_agregar_cola.pack(side="left", fill="x", expand=True)
        ttk.Button(frm_acciones, text="⚙ Opciones avanzadas", command=self._alternar_opciones_avanzadas, bootstyle="secondary-outline", cursor="hand2").pack(side="left", padx=(7, 0))

        self.frm_avanzadas = ttk.Frame(self.card_frm, style="Card.TFrame")
        self.frm_avanzadas.pack(fill="x", pady=(2, 5))

        self.frm_calidades = ttk.Frame(self.frm_avanzadas, style="Card.TFrame")
        self.frm_calidades.pack(fill="x", pady=(0, 7))
        ttk.Label(self.frm_calidades, text="Calidad", style="Card.TLabel").pack(anchor="w")
        self.combo_calidad = ttk.Combobox(self.frm_calidades, values=["🔄 Automática (recomendada)", "4K (2160p)", "2K (1440p)", "1080p", "720p", "Mejor disponible"], state="readonly")
        self.combo_calidad.pack(fill="x")
        self.combo_calidad.set(getattr(self, "_calidad_guardada", None) or "🔄 Automática (recomendada)")
        self.lbl_ayuda_calidad = ttk.Label(self.frm_calidades, text="Mejor resolución disponible sin forzar una resolución superior a la original.", style="Card.TLabel", font=("Segoe UI", 7), wraplength=500, justify="left")
        self.lbl_ayuda_calidad.pack(anchor="w", pady=(2, 0))
        ttk.Label(self.frm_calidades, text="Formato de salida", style="Card.TLabel").pack(anchor="w", pady=(4, 0))
        self.combo_formato = ttk.Combobox(self.frm_calidades, values=["MP4", "MKV", "WEBM"], state="readonly")
        self.combo_formato.pack(fill="x")
        self.combo_formato.set(getattr(self, "_formato_guardado", None) or "MP4")

        self.incluir_letras = ttk.BooleanVar(value=False)
        self.chk_letras = ttk.Checkbutton(self.frm_avanzadas, text="🎤 Descargar letras (.lrc)", variable=self.incluir_letras, bootstyle="round-toggle")
        self.incluir_caratula = ttk.BooleanVar(value=True)
        ttk.Checkbutton(self.frm_avanzadas, text="🖼 Guardar carátula/miniatura", variable=self.incluir_caratula, bootstyle="round-toggle").pack(anchor="w", pady=(0, 3))
        ttk.Checkbutton(self.frm_avanzadas, text="📝 Descargar subtítulos (.srt)", variable=self.incluir_subtitulos, bootstyle="round-toggle").pack(anchor="w", pady=(0, 3))
        self.recortar_clip = ttk.BooleanVar(value=False)
        ttk.Checkbutton(self.frm_avanzadas, text="✂ Recortar clip (inicio/fin)", variable=self.recortar_clip, bootstyle="round-toggle", command=lambda: self._toggle_frm_recorte()).pack(anchor="w", pady=(0, 3))

        self.frm_recorte = ttk.Frame(self.frm_avanzadas, style="Card.TFrame")
        ttk.Label(self.frm_recorte, text="Inicio", style="Card.TLabel").pack(side="left")
        self.entry_recorte_inicio = ttk.Entry(self.frm_recorte, width=9)
        self.entry_recorte_inicio.insert(0, "00:00")
        self.entry_recorte_inicio.pack(side="left", padx=(5, 12))
        ttk.Label(self.frm_recorte, text="Fin", style="Card.TLabel").pack(side="left")
        self.entry_recorte_fin = ttk.Entry(self.frm_recorte, width=9)
        self.entry_recorte_fin.insert(0, "00:30")
        self.entry_recorte_fin.pack(side="left", padx=(5, 0))

        self.frm_avanzadas.pack_forget()

        frm_botones = ttk.Frame(self.card_frm, style="Card.TFrame")
        self.frm_botones_descarga = frm_botones
        frm_botones.pack(fill="x", pady=(5, 0))
        self.btn_descargar = ttk.Button(frm_botones, text="＋ Iniciar Descarga", command=self.iniciar_descarga, style="Hero.TButton", cursor="hand2", state="disabled")
        self.btn_descargar.pack(side="left", fill="x", expand=True, ipady=2)
        self.btn_cancelar = ttk.Button(frm_botones, text="✕", command=self.solicitar_cancelacion, bootstyle="danger-outline", cursor="hand2", state="disabled", width=4)
        self.btn_cancelar.pack(side="left", padx=(7, 0), ipady=2)
        self.btn_pausar = ttk.Button(frm_botones, text="⏸ Pausar", command=self._pausar_reanudar_descarga, bootstyle="warning-outline", cursor="hand2", state="disabled")
        self.btn_pausar.pack(side="left", padx=(7, 0), ipady=2)

        # Cola
        frm_cola = ttk.Labelframe(columna_central, text="  Download Queue  ", padding=10, style="Card.TLabelframe")
        frm_cola.grid(row=1, column=0, sticky="nsew", pady=(0, 8))
        frm_cola.rowconfigure(0, weight=1)
        frm_cola.columnconfigure(0, weight=1)
        self.tree_cola = ttk.Treeview(frm_cola, columns=("Num", "URL"), show="headings", height=6, bootstyle="info")
        self.tree_cola.heading("Num", text="#")
        self.tree_cola.heading("URL", text="Archivo / enlace")
        self.tree_cola.column("Num", width=38, anchor="center")
        self.tree_cola.column("URL", width=400, anchor="w")
        self.tree_cola.grid(row=0, column=0, sticky="nsew", pady=(0, 7))
        frm_cola_btns = ttk.Frame(frm_cola, style="Card.TFrame")
        frm_cola_btns.grid(row=1, column=0, sticky="ew")
        ttk.Button(frm_cola_btns, text="↑", command=self._cola_subir, bootstyle="secondary-outline", cursor="hand2", width=3).pack(side="left", padx=(0, 4))
        ttk.Button(frm_cola_btns, text="↓", command=self._cola_bajar, bootstyle="secondary-outline", cursor="hand2", width=3).pack(side="left", padx=(0, 4))
        ttk.Button(frm_cola_btns, text="Quitar", command=self._cola_quitar, bootstyle="danger-outline", cursor="hand2").pack(side="left", padx=(0, 4))
        ttk.Button(frm_cola_btns, text="Vaciar", command=self._cola_vaciar, bootstyle="danger-outline", cursor="hand2").pack(side="left")

        frm_progreso = ttk.Frame(columna_central, style="App.TFrame")
        frm_progreso.grid(row=2, column=0, sticky="ew")
        self.lbl_cola = ttk.Label(frm_progreso, text="Cola: en espera", style="Status.TLabel", font=("Segoe UI", 8, "bold"))
        self.lbl_cola.pack(anchor="w")
        self.barra_cola = ttk.Progressbar(frm_progreso, orient="horizontal", mode="determinate", bootstyle="info")
        self.barra_cola.pack(fill="x", pady=(3, 5))
        self.barra = ttk.Progressbar(frm_progreso, orient="horizontal", mode="determinate", bootstyle="success")
        self.barra.pack(fill="x", pady=(0, 4))
        self.lbl_estado = ttk.Label(frm_progreso, text="Archivo: listo", style="Status.TLabel")
        self.lbl_estado.pack(anchor="w")

        # ---------------------------------------------------------
        # PANEL DERECHO: TEMAS, ESTADO Y CONSOLA CONTEXTUAL
        # ---------------------------------------------------------
        self.panel_derecho = ttk.Frame(self.tab_descargar, style="App.TFrame")
        self.panel_derecho.grid(row=1, column=1, sticky="nsew", padx=(8, 0))
        self.panel_derecho.rowconfigure(2, weight=1)

        card_estadisticas = ttk.Labelframe(self.panel_derecho, text="  Estadísticas Rápidas  ", padding=12, style="Card.TLabelframe")
        card_estadisticas.pack(fill="x", pady=(0, 8))

        self.lbl_stat_total = ttk.Label(card_estadisticas, text="📥 0 descargas totales", style="Context.TLabel", font=("Segoe UI", 10, "bold"))
        self.lbl_stat_total.pack(anchor="w", pady=(0, 5))

        self.lbl_stat_desglose = ttk.Label(card_estadisticas, text="🎬 0 videos  •  🎵 0 audios", style="ContextMuted.TLabel")
        self.lbl_stat_desglose.pack(anchor="w", pady=(0, 5))

        self.lbl_stat_espacio = ttk.Label(card_estadisticas, text="💾 Calculando espacio usado...", style="ContextMuted.TLabel", wraplength=340, justify="left")
        self.lbl_stat_espacio.pack(anchor="w")

        card_estado = ttk.Labelframe(self.panel_derecho, text="  Contextual Task Console  ", padding=12, style="Card.TLabelframe")
        card_estado.pack(fill="both", expand=True, pady=(0, 8))
        self.lbl_contexto_estado = ttk.Label(card_estado, text="● Sistema listo", style="Context.TLabel", font=("Segoe UI", 10, "bold"))
        self.lbl_contexto_estado.pack(anchor="w", pady=(0, 4))
        self.lbl_contexto_tarea = ttk.Label(card_estado, text="Pega un enlace para iniciar una descarga.", style="ContextMuted.TLabel", wraplength=360, justify="left")
        self.lbl_contexto_tarea.pack(anchor="w", pady=(0, 10))
        self.progress_contexto = ttk.Progressbar(card_estado, maximum=100, value=0, bootstyle="info")
        self.progress_contexto.pack(fill="x", pady=(0, 12))
        self.txt_contexto_log = tk.Text(card_estado, height=6, wrap="word", font=("Consolas", 8),
                                         relief="flat", borderwidth=0, state="disabled")
        self.txt_contexto_log.pack(fill="both", expand=True, anchor="nw", padx=2, pady=4)
        self._log_contextual("Interfaz inicializada...")
        self._log_contextual("Lista para tareas de descarga.")

        # Construir las demás páginas usando la lógica existente.
        self._construir_pestana_organizador()
        self._construir_pestana_historial()
        self._construir_pestana_ajustes()
        self._seleccionar_pagina("Descargas")
        if self.idioma_actual == "en":
            self._aplicar_traducciones()
        self._instalar_tooltips()

    def _seleccionar_pagina(self, pagina):
        mapa = {
            "Descargas": 0,
            "Organizador y Metadatos": 1,
            "Historial": 2,
            "Ajustes": 3,
        }
        indice = mapa.get(pagina, 0)
        try:
            self.notebook.select(indice)
        except Exception:
            return
        self.pagina_actual = pagina
        nombres = {"Descargas": "Descargas", "Organizador y Metadatos": "Organizador", "Historial": "Historial", "Ajustes": "Ajustes"}
        activo = "Dashboard" if pagina == "Descargas" else nombres.get(pagina, "Dashboard")
        for nombre, boton in getattr(self, "sidebar_buttons", {}).items():
            boton.configure(style="SidebarActive.TButton" if nombre == activo else "Sidebar.TButton")

    def _alternar_opciones_avanzadas(self):
        if self.frm_avanzadas.winfo_ismapped():
            self.frm_avanzadas.pack_forget()
        else:
            self.frm_avanzadas.pack(fill="x", pady=(2, 5), before=self.frm_botones_descarga)

    def _construir_pestana_ajustes(self):
        self.frm_ajustes = ttk.Frame(self.tab_ajustes, style="App.TFrame")
        self.frm_ajustes.pack(fill="both", expand=True)

        ttk.Label(self.frm_ajustes, text="⚙ Configuración", style="Title.TLabel").pack(anchor="w", pady=(0, 12))

        card = ttk.Labelframe(self.frm_ajustes, text=" Preferencias generales ", padding=15, style="Card.TLabelframe")
        card.pack(fill="x", pady=(0, 10))

        ttk.Label(card, text="Carpeta de destino", style="Card.TLabel").pack(anchor="w")
        frm_carpeta = ttk.Frame(card, style="Card.TFrame")
        frm_carpeta.pack(fill="x", pady=(2, 10))
        self.lbl_carpeta = ttk.Label(frm_carpeta, text=self.carpeta_destino, style="Card.TLabel", font=("Segoe UI", 8))
        self.lbl_carpeta.pack(side="left", fill="x", expand=True)
        self.btn_cambiar_carpeta = ttk.Button(frm_carpeta, text="📂 Cambiar", command=self.elegir_carpeta, bootstyle="secondary-outline", cursor="hand2")
        self.btn_cambiar_carpeta.pack(side="right")

        ttk.Label(card, text="Tema", style="Card.TLabel").pack(anchor="w")
        self.combo_tema = ttk.Combobox(card, values=list(TEMAS.keys()), state="readonly")
        self.combo_tema.set(self.tema_actual)
        self.combo_tema.pack(fill="x", pady=(2, 10))
        self.combo_tema.bind("<<ComboboxSelected>>", lambda e: self.aplicar_tema(self.combo_tema.get()))

        ttk.Label(card, text="Idioma de interfaz", style="Card.TLabel").pack(anchor="w")
        self.combo_idioma = ttk.Combobox(card, values=["Español", "English"], state="readonly")
        self.combo_idioma.set("Español" if self.idioma_actual == "es" else "English")
        self.combo_idioma.pack(fill="x", pady=(2, 10))
        self.combo_idioma.bind("<<ComboboxSelected>>", lambda e: self._cambiar_idioma())

        ttk.Label(card, text="Idioma de subtítulos", style="Card.TLabel").pack(anchor="w")
        self.combo_subtitulos = ttk.Combobox(card, values=["es,en", "es", "en", "es,pt", "en,es"], state="readonly")
        self.combo_subtitulos.set(self.idioma_subtitulos)
        self.combo_subtitulos.pack(fill="x", pady=(2, 10))
        self.combo_subtitulos.bind("<<ComboboxSelected>>", lambda e: self._guardar_configuracion())

        ttk.Label(card, text="Calidad por defecto", style="Card.TLabel").pack(anchor="w")
        self.combo_calidad_ajustes = ttk.Combobox(card, values=["🔄 Automática (recomendada)", "4K (2160p)", "2K (1440p)", "1080p", "720p", "Mejor disponible"], state="readonly")
        self.combo_calidad_ajustes.set(getattr(self, "_calidad_guardada", None) or "🔄 Automática (recomendada)")
        self.combo_calidad_ajustes.pack(fill="x", pady=(2, 10))

        ttk.Label(card, text="Formato por defecto", style="Card.TLabel").pack(anchor="w")
        self.combo_formato_ajustes = ttk.Combobox(card, values=["MP4", "MKV", "WEBM", "MP3", "WAV", "OGG"], state="readonly")
        self.combo_formato_ajustes.set(getattr(self, "_formato_guardado", None) or "MP4")
        self.combo_formato_ajustes.pack(fill="x", pady=(2, 10))

        ttk.Label(card, text="Límite de velocidad", style="Card.TLabel").pack(anchor="w")
        self.combo_velocidad = ttk.Combobox(card, values=["Sin límite", "512 KB/s", "1 MB/s", "2 MB/s", "5 MB/s", "10 MB/s"], state="readonly")
        self.combo_velocidad.set(getattr(self, "_velocidad_guardada", None) or "Sin límite")
        self.combo_velocidad.pack(fill="x", pady=(2, 10))

        frm_ytdlp = ttk.Frame(card, style="Card.TFrame")
        frm_ytdlp.pack(fill="x", pady=(4, 0))
        self.lbl_version_ytdlp = ttk.Label(frm_ytdlp, text=f"yt-dlp: v{ytdlp_version() or '?'}", style="Card.TLabel", font=("Segoe UI", 9, "bold"))
        self.lbl_version_ytdlp.pack(side="left", fill="x", expand=True)
        self.btn_actualizar_ytdlp = ttk.Button(frm_ytdlp, text="🔄 Buscar actualización", command=lambda: self.actualizar_yt_dlp(manual=True), bootstyle="secondary-outline", cursor="hand2")
        self.btn_actualizar_ytdlp.pack(side="right")

        frm_botones_ajustes = ttk.Frame(self.frm_ajustes, style="App.TFrame")
        frm_botones_ajustes.pack(fill="x", pady=(0, 10))
        ttk.Button(frm_botones_ajustes, text="ℹ Acerca de", command=self._mostrar_acerca_de, bootstyle="secondary-outline", cursor="hand2").pack(side="right", padx=(6, 0))
        ttk.Button(frm_botones_ajustes, text="💾 Guardar configuración", command=self._guardar_ajustes, bootstyle="primary", cursor="hand2").pack(side="right")

    def _mostrar_acerca_de(self):
        ventana = tk.Toplevel(self.root)
        ventana.title("Acerca de")
        ventana.geometry("360x230")
        ventana.resizable(False, False)
        ventana.grab_set()

        tk.Label(ventana, text="⬇", font=("Segoe UI", 32)).pack(pady=(20, 4))
        tk.Label(ventana, text="Centro de Medios", font=("Segoe UI", 11, "bold")).pack()
        tk.Label(ventana, text=f"Versión {APP_VERSION}", font=("Segoe UI", 9)).pack(pady=(4, 10))
        tk.Label(ventana, text=f"yt-dlp: v{ytdlp_version() or '?'}", font=("Segoe UI", 8)).pack()
        ttk.Button(ventana, text="Cerrar", command=ventana.destroy, bootstyle="secondary", cursor="hand2").pack(pady=16)

    def _guardar_ajustes(self):
        self.carpeta_destino = getattr(self, "carpeta_destino", CARPETA_VIDEOS)
        if hasattr(self, "combo_tema"):
            self.tema_actual = self.combo_tema.get() or self.tema_actual
        if hasattr(self, "combo_subtitulos"):
            self.idioma_subtitulos = self.combo_subtitulos.get() or "es,en"
        if hasattr(self, "combo_calidad_ajustes"):
            self._calidad_guardada = self.combo_calidad_ajustes.get()
        if hasattr(self, "combo_formato_ajustes"):
            self._formato_guardado = self.combo_formato_ajustes.get()
        if hasattr(self, "combo_velocidad"):
            self._velocidad_guardada = self.combo_velocidad.get()
        self._guardar_configuracion()
        if hasattr(self, "combo_calidad"):
            self._toggle_calidad()
        self.lbl_estado.config(text="Configuración guardada" if self.idioma_actual == "es" else "Settings saved")

    def _cambiar_idioma(self):
        self.idioma_actual = "en" if self.combo_idioma.get() == "English" else "es"
        self._guardar_configuracion()
        self._aplicar_traducciones()

    def _aplicar_traducciones(self):
        idioma = self.idioma_actual
        mapa = I18N[idioma]
        inverso = {v: k for k, v in I18N["en"].items()} if idioma == "es" else {}
        def traducir(texto):
            if idioma == "es":
                return inverso.get(texto, texto)
            return mapa.get(texto, texto)
        def recorrer(widget):
            try:
                texto = widget.cget("text")
                if texto:
                    widget.configure(text=traducir(texto))
            except Exception:
                pass
            for hijo in widget.winfo_children():
                recorrer(hijo)
        recorrer(self.root)
        try:
            for tab_id in self.notebook.tabs():
                actual = self.notebook.tab(tab_id, "text").strip()
                limpio = actual.replace("⬇ ", "").replace("🎵 ", "").replace("📁 ", "").replace("⚙ ", "")
                traducido = traducir(limpio)
                prefijo = actual[:2] if actual[:1] in "⬇🎵📁⚙" else ""
                self.notebook.tab(tab_id, text=f"{prefijo}{traducido} ")
        except Exception:
            pass

    def _vigilar_modo_windows(self):
        if self.tema_actual == "Automático (Sistema)" and hasattr(self, "combo_tema"):
            modo = detectar_modo_windows()
            if getattr(self, "_ultimo_modo_windows", None) != modo:
                self._ultimo_modo_windows = modo
                self.aplicar_tema("Automático (Sistema)")
        self.root.after(3000, self._vigilar_modo_windows)

    def _instalar_atajos(self):
        # Tk Text ya pega con su propio binding de clase. Enlazar Control+V
        # globalmente corre después de ese binding y duplicaba la inserción.
        self.entry_url.bind("<Control-v>", self._atajo_pegar)
        self.entry_url.bind("<Control-V>", self._atajo_pegar)
        self.root.bind_all("<Return>", self._atajo_enter)
        self.root.bind_all("<Escape>", self._atajo_escape)

    def _atajo_pegar(self, event=None):
        try:
            texto = self.root.clipboard_get().strip()
        except Exception:
            return "break"
        if texto and hasattr(self, "entry_url"):
            try:
                self.entry_url.insert(tk.INSERT, texto)
                self.validar_entrada()
            except Exception:
                pass
        return "break"

    def _atajo_enter(self, event=None):
        if hasattr(self, "btn_descargar") and str(self.btn_descargar.cget("state")) != "disabled":
            self.iniciar_descarga()
        return "break"

    def _atajo_escape(self, event=None):
        if getattr(self, "_descarga_en_curso", False):
            self.solicitar_cancelacion()
        return "break"

    def _crear_icono_tray(self):
        if PILImage is None:
            return None
        imagen = PILImage.new("RGBA", (64, 64), (14, 14, 20, 255))
        from PIL import ImageDraw
        draw = ImageDraw.Draw(imagen)
        draw.rectangle((10, 8, 54, 56), outline=(124, 92, 255, 255), width=5)
        draw.polygon([(25, 22), (25, 44), (46, 33)], fill=(124, 92, 255, 255))
        return imagen

    def _configurar_tray(self):
        try:
            self.root.protocol("WM_DELETE_WINDOW", self._cerrar_aplicacion)
            self.root.bind("<Unmap>", self._al_minimizar)
        except Exception:
            pass
        if pystray is None:
            return
        try:
            imagen = self._crear_icono_tray()
            menu = pystray.Menu(
                pystray.MenuItem("Mostrar", lambda icon, item: self.root.after(0, self._restaurar_desde_tray)),
                pystray.MenuItem("Salir", lambda icon, item: self.root.after(0, self._cerrar_aplicacion))
            )
            self._tray_icon = pystray.Icon("Centro de Medios", imagen, "Centro de Medios", menu)
            threading.Thread(target=self._tray_icon.run, daemon=True).start()
        except Exception as e:
            registrar_error("configurar_tray", e)

    def _al_minimizar(self, event=None):
        try:
            if self.root.state() == "iconic" and self._tray_icon:
                self.root.after(50, self.root.withdraw)
        except Exception:
            pass

    def _restaurar_desde_tray(self):
        try:
            self.root.deiconify()
            self.root.state("normal")
            self.root.lift()
            self.root.focus_force()
        except Exception:
            pass

    def _cerrar_aplicacion(self):
        try:
            if self._tray_icon:
                self._tray_icon.stop()
        except Exception:
            pass
        try:
            self._guardar_configuracion()
        except Exception:
            pass
        self.root.destroy()

    def _actualizar_indicador_conexion(self):
        threading.Thread(target=self._comprobar_conexion_hilo, daemon=True).start()

    def _comprobar_conexion_hilo(self):
        conectado = self.hay_conexion_internet()
        self.root.after(0, lambda c=conectado: self._mostrar_estado_conexion(c))
        self.root.after(15000, self._actualizar_indicador_conexion)

    def _mostrar_estado_conexion(self, conectado):
        if not hasattr(self, "lbl_conexion"):
            return
        texto = "● Conectado" if conectado else "● Sin conexión"
        color = "#22c55e" if conectado else "#ef4444"
        self.lbl_conexion.config(text=texto, foreground=color)
        if hasattr(self, "lbl_quick_conexion"):
            self.lbl_quick_conexion.config(text=texto, foreground=color)
        if hasattr(self, "lbl_contexto_estado"):
            self.lbl_contexto_estado.config(text=texto, foreground=color)
        if hasattr(self, "_ultimo_estado_conexion") and self._ultimo_estado_conexion != conectado:
            self._log_contextual("Conexión restablecida." if conectado else "Se perdió la conexión a internet.")
        self._ultimo_estado_conexion = conectado

    def _exportar_historial(self):
        if not self.historial_completo:
            messagebox.showinfo("Historial vacío", "No hay registros para exportar.")
            return
        ruta = filedialog.asksaveasfilename(
            title="Exportar historial",
            defaultextension=".json",
            filetypes=[("JSON", "*.json"), ("CSV", "*.csv")]
        )
        if not ruta:
            return
        try:
            if ruta.lower().endswith(".csv"):
                with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
                    campos = ["id", "tipo", "titulo", "fecha", "url"]
                    writer = csv.DictWriter(f, fieldnames=campos)
                    writer.writeheader()
                    writer.writerows(self.historial_completo)
            else:
                with open(ruta, "w", encoding="utf-8") as f:
                    json.dump(self.historial_completo, f, ensure_ascii=False, indent=2)
            messagebox.showinfo("Exportación", f"Historial exportado correctamente:\n{ruta}")
        except Exception as e:
            registrar_error("exportar_historial", e)
            messagebox.showerror("Error", "No se pudo exportar el historial.")

    def _importar_historial(self):
        ruta = filedialog.askopenfilename(
            title="Importar historial",
            filetypes=[("Historial", "*.json *.csv"), ("JSON", "*.json"), ("CSV", "*.csv")]
        )
        if not ruta:
            return
        try:
            if ruta.lower().endswith(".csv"):
                with open(ruta, "r", encoding="utf-8-sig", newline="") as f:
                    registros = list(csv.DictReader(f))
            else:
                with open(ruta, "r", encoding="utf-8") as f:
                    registros = json.load(f)
            if not isinstance(registros, list):
                raise ValueError("El archivo no contiene una lista de registros.")
            existentes = {r.get("url") for r in self.historial_completo if r.get("url")}
            agregados = 0
            for r in registros:
                if not isinstance(r, dict):
                    continue
                r = {k: r.get(k, "") for k in ["id", "tipo", "titulo", "fecha", "url"]}
                if not r["id"]:
                    r["id"] = uuid.uuid4().hex
                if r["url"] and r["url"] in existentes:
                    continue
                if not r["titulo"]:
                    continue
                self.historial_completo.append(r)
                if r["url"]:
                    existentes.add(r["url"])
                agregados += 1
            self.historial_completo = self.historial_completo[-200:][::-1]
            self._sincronizar_historial_en_disco()
            self._refrescar_tree_historial(self.historial_completo)
            self._actualizar_contador_descargas()
            messagebox.showinfo("Importación", f"Se importaron {agregados} registros nuevos.")
        except Exception as e:
            registrar_error("importar_historial", e)
            messagebox.showerror("Error", "No se pudo importar el historial.")

    def _instalar_tooltips(self):
        elementos = [
            (getattr(self, "btn_agregar_cola", None), "Agrega los enlaces a la cola de descarga."),
            (getattr(self, "btn_descargar", None), "Inicia la descarga de todos los elementos de la cola."),
            (getattr(self, "btn_cancelar", None), "Cancela la descarga en curso."),
            (getattr(self, "btn_siempre_visible", None), "Mantiene la ventana encima de las demás ventanas."),
            (getattr(self, "btn_compacto", None), "Reduce la interfaz para ocupar menos espacio."),
            (getattr(self, "btn_actualizar_ytdlp", None), "Busca e instala una versión nueva de yt-dlp."),
        ]
        for widget, texto in elementos:
            if widget is not None:
                try:
                    ToolTip(widget, text=texto, bootstyle="info")
                except Exception:
                    try:
                        ToolTip(widget, text=texto)
                    except Exception:
                        pass

    # -------------------------------------------------------------
    # ORGANIZADOR DE MÚSICA DE FASES (MÓDULO INTEGRADO)
    # -------------------------------------------------------------

    def _construir_pestana_historial(self):
        frm_titulo = ttk.Frame(self.tab_historial)
        frm_titulo.pack(fill="x", pady=(0, 10))

        ttk.Label(frm_titulo, text="📁 Historial de sesión", style="Card.TLabel",
                   font=("Segoe UI", 11, "bold")).pack(side="left")

        ttk.Button(frm_titulo, text="🗑 Limpiar historial", command=self._limpiar_historial_completo,
                   bootstyle="danger-outline", cursor="hand2").pack(side="right")
        ttk.Button(frm_titulo, text="📥 Importar", command=self._importar_historial,
                   bootstyle="secondary-outline", cursor="hand2").pack(side="right", padx=(0, 6))
        ttk.Button(frm_titulo, text="📤 Exportar", command=self._exportar_historial,
                   bootstyle="secondary-outline", cursor="hand2").pack(side="right", padx=(0, 6))

        frm_buscar = ttk.Frame(self.tab_historial)
        frm_buscar.pack(fill="x", pady=(0, 8))

        ttk.Label(frm_buscar, text="🔎", style="Card.TLabel").pack(side="left", padx=(0, 6))

        self.var_buscar_historial = ttk.StringVar()
        self.entry_buscar_historial = ttk.Entry(frm_buscar, textvariable=self.var_buscar_historial)
        self.entry_buscar_historial.pack(side="left", fill="x", expand=True)
        self.entry_buscar_historial.insert(0, "")
        self.var_buscar_historial.trace_add("write", lambda *args: self._filtrar_historial())

        ttk.Button(frm_buscar, text="✕", width=3, command=self._limpiar_busqueda_historial,
                   bootstyle="secondary-outline", cursor="hand2").pack(side="left", padx=(6, 0))

        self.tree_historial = ttk.Treeview(
            self.tab_historial, columns=("Tipo", "Archivo"), show="headings",
            height=16, bootstyle="info"
        )
        self.tree_historial.heading("Tipo", text="Tipo")
        self.tree_historial.heading("Archivo", text="Nombre del video")
        self.tree_historial.column("Tipo", width=60, anchor="center")
        self.tree_historial.column("Archivo", width=200, anchor="w")
        self.tree_historial.pack(fill="both", expand=True)
        self.tree_historial.bind("<Double-1>", self._abrir_desde_historial)
        self.tree_historial.bind("<Button-3>", self._mostrar_menu_historial)

        self.menu_historial = tk.Menu(self.tree_historial, tearoff=0)
        self.menu_historial.add_command(label="▶ Abrir archivo", command=self._menu_abrir_archivo)
        self.menu_historial.add_command(label="📂 Abrir carpeta contenedora", command=self._menu_abrir_carpeta)
        self.menu_historial.add_separator()
        self.menu_historial.add_command(label="🗑 Eliminar del historial", command=self._menu_eliminar_registro)
        self.menu_historial.add_command(label="⚠ Eliminar archivo del disco", command=self._menu_eliminar_archivo_disco)

        self._cargar_historial_guardado()

    def _construir_pestana_organizador(self):
        self.ruta_org_carpeta = tk.StringVar(value=self.carpeta_destino)

        frm_dir = ttk.Labelframe(self.tab_organizar, text=" 1. Selecciona tu carpeta de música/videos ", padding=10)
        frm_dir.pack(fill="x", pady=(0, 8))

        ttk.Entry(frm_dir, textvariable=self.ruta_org_carpeta, state="readonly").pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(frm_dir, text="📂 Buscar Carpeta...", command=self._org_seleccionar_carpeta, bootstyle="secondary").pack(side="right")

        frm_fase = ttk.Labelframe(self.tab_organizar, text=" 2. Selecciona la Fase de Ejecución ", padding=10)
        frm_fase.pack(fill="x", pady=(0, 8))

        ttk.Label(frm_fase, text="Estrategia:").pack(side="left", padx=(0, 6))
        self.combo_fase = ttk.Combobox(frm_fase, values=[
            "Fase 1: Reparar Audio de Video (Opus/Otros -> AAC para Windows)",
            "Fase 2: Buscar Número de Pista y Género (MusicBrainz)",
            "Fase 3: Buscar Solo Compositores (Escaneo Profundo de Obras)",
            "Fase 4: Normalizar Volumen (Loudness parejo entre canciones)",
            "Fase 5: Descargar Carátulas Faltantes (MusicBrainz + Cover Art Archive)",
            "Fase 6: Convertir Extensiones (Video -> MP4 / Audio -> MP3)",
            "Fase 7: Ajustar Fecha de Creación (usa la etiqueta 'Fecha' del MP3)",
            "Fase 8: Buscar Letras Faltantes (.lrc) para Canciones",
            "Fase 9: Buscar Subtítulos Faltantes (.srt) para Videos (búsqueda en YouTube)"
        ], state="readonly", width=62)
        self.combo_fase.current(0)
        self.combo_fase.pack(side="left", fill="x", expand=True)
        self.combo_fase.bind("<<ComboboxSelected>>", lambda e: self._org_actualizar_preview_archivos())

        self.var_org_confirmar = ttk.BooleanVar(value=True)
        ttk.Checkbutton(frm_fase, text="🔍 Revisar cambios antes de guardar", variable=self.var_org_confirmar,
                         bootstyle="round-toggle").pack(side="left", padx=(12, 0))

        self.lbl_org_preview = ttk.Label(self.tab_organizar, text="", style="Subtitle.TLabel")
        self.lbl_org_preview.pack(anchor="w", pady=(0, 6))

        frm_botones_org = ttk.Frame(self.tab_organizar, style="App.TFrame")
        frm_botones_org.pack(fill="x", pady=(0, 8))
        self.btn_iniciar_org = ttk.Button(frm_botones_org, text="🚀 Iniciar Fase Seleccionada", command=self._org_iniciar_hilo, bootstyle="success")
        self.btn_iniciar_org.pack(side="left", fill="x", expand=True)
        self.btn_cancelar_org = ttk.Button(frm_botones_org, text="✕ Cancelar", command=self._org_solicitar_cancelacion, bootstyle="danger-outline", cursor="hand2", state="disabled")
        self.btn_cancelar_org.pack(side="left", padx=(7, 0))

        frm_consola = ttk.Labelframe(self.tab_organizar, text=" Consola de Diagnóstico y Progreso ", padding=10)
        frm_consola.pack(fill="both", expand=True, pady=(0, 8))

        self.txt_consola = tk.Text(frm_consola, height=8, bg="#10141e", fg="#c9d1d9", font=("Consolas", 9), state="disabled")
        self.txt_consola.pack(side="left", fill="both", expand=True)
        self.txt_consola.tag_config("exito", foreground="#22c55e")
        self.txt_consola.tag_config("error", foreground="#ef4444")
        self.txt_consola.tag_config("aviso", foreground="#eab308")
        self.txt_consola.tag_config("sistema", foreground="#7c5cff", font=("Consolas", 9, "bold"))

        scrollbar = ttk.Scrollbar(frm_consola, command=self.txt_consola.yview)
        scrollbar.pack(side="right", fill="y")
        self.txt_consola.config(yscrollcommand=scrollbar.set)

        frm_progreso_org = ttk.Frame(self.tab_organizar, style="App.TFrame")
        frm_progreso_org.pack(fill="x")
        self.progress_org = ttk.Progressbar(frm_progreso_org, orient="horizontal", mode="determinate", bootstyle="info-striped")
        self.progress_org.pack(side="left", fill="x", expand=True)
        self.lbl_progreso_org = ttk.Label(frm_progreso_org, text="0/0", style="Card.TLabel", font=("Segoe UI", 8, "bold"))
        self.lbl_progreso_org.pack(side="left", padx=(8, 0))
        self.root.after(200, self._org_monitor_progreso)
        self._org_actualizar_preview_archivos()

    def _org_seleccionar_carpeta(self):
        carpeta = filedialog.askdirectory(initialdir=self.ruta_org_carpeta.get())
        if carpeta:
            self.ruta_org_carpeta.set(carpeta)
            self._org_log(f"[SISTEMA] Carpeta seleccionada: {carpeta}")
            self._org_actualizar_preview_archivos()

    def _org_log(self, texto):
        if "[✓]" in texto or "[+]" in texto:
            tag = "exito"
        elif "[ERROR]" in texto:
            tag = "error"
        elif "[AVISO]" in texto or "[!]" in texto or "⚠" in texto:
            tag = "aviso"
        elif "[SISTEMA]" in texto:
            tag = "sistema"
        else:
            tag = None
        self.txt_consola.config(state="normal")
        if tag:
            self.txt_consola.insert(tk.END, texto + "\n", tag)
        else:
            self.txt_consola.insert(tk.END, texto + "\n")
        self.txt_consola.see(tk.END)
        self.txt_consola.config(state="disabled")

    def _org_actualizar_preview_archivos(self):
        if not hasattr(self, "lbl_org_preview"):
            return
        ruta = self.ruta_org_carpeta.get()
        if not os.path.isdir(ruta):
            self.lbl_org_preview.config(text="⚠ La carpeta seleccionada no existe.")
            return
        fase_index = self.combo_fase.current()
        try:
            if fase_index == 0:
                archivos = [f for f in os.listdir(ruta) if f.lower().endswith(EXTENSIONES_CONVERTIBLES) and not f.endswith("_win.mp4")]
                etiqueta = "video(s) para reparar audio"
            elif fase_index == 3:
                archivos = [f for f in os.listdir(ruta) if f.lower().endswith('.mp3') and not f.endswith('_norm.mp3')]
                etiqueta = "MP3 para normalizar"
            elif fase_index == 5:
                archivos = [f for f in os.listdir(ruta)
                            if (f.lower().endswith(EXTENSIONES_CONVERTIBLES) and not f.lower().endswith('.mp4'))
                            or f.lower().endswith(EXTENSIONES_AUDIO_CONVERTIBLES)]
                etiqueta = "archivo(s) para convertir a MP4/MP3"
            elif fase_index == 6:
                archivos = [f for f in os.listdir(ruta) if f.lower().endswith('.mp3')]
                etiqueta = "MP3 con etiqueta de fecha"
            elif fase_index == 7:
                archivos = [f for f in os.listdir(ruta) if f.lower().endswith('.mp3')
                            and not os.path.exists(os.path.join(ruta, os.path.splitext(f)[0] + ".lrc"))]
                etiqueta = "MP3 sin letras (.lrc)"
            elif fase_index == 8:
                archivos = [f for f in os.listdir(ruta) if f.lower().endswith(EXTENSIONES_CONVERTIBLES)
                            and not self._org_tiene_subtitulos(os.path.join(ruta, f))]
                etiqueta = "video(s) sin subtítulos (.srt)"
            else:
                archivos = [f for f in os.listdir(ruta) if f.lower().endswith('.mp3')]
                etiqueta = "MP3 encontrados"
        except Exception:
            self.lbl_org_preview.config(text="⚠ No se pudo leer la carpeta.")
            return
        cantidad = len(archivos)
        if cantidad == 0:
            self.lbl_org_preview.config(text="No se encontraron archivos compatibles con esta fase.")
        else:
            self.lbl_org_preview.config(text=f"📂 {cantidad} {etiqueta}")

    def _org_solicitar_cancelacion(self):
        self.cancelar_organizador.set()
        self._org_log("\n[SISTEMA] Cancelación solicitada por el usuario...")
        self.btn_cancelar_org.config(state="disabled")

    def _org_monitor_progreso(self):
        if hasattr(self, "lbl_progreso_org") and hasattr(self, "progress_org"):
            try:
                actual = int(self.progress_org["value"])
                total = int(float(self.progress_org["maximum"])) if self.progress_org["maximum"] else 0
            except Exception:
                actual, total = 0, 0
            self.lbl_progreso_org.config(text=f"{actual}/{total}")
        if hasattr(self, "btn_cancelar_org") and hasattr(self, "btn_iniciar_org"):
            en_curso = str(self.btn_iniciar_org.cget("state")) == "disabled"
            nuevo_estado = "normal" if en_curso else "disabled"
            if str(self.btn_cancelar_org.cget("state")) != nuevo_estado:
                self.btn_cancelar_org.config(state=nuevo_estado)
        self.root.after(200, self._org_monitor_progreso)

    def _org_preguntar_abrir_carpeta(self):
        if messagebox.askyesno("Abrir carpeta", "¿Quieres abrir la carpeta con los archivos procesados?"):
            try:
                abrir_con_aplicacion_sistema(self.ruta_org_carpeta.get())
            except Exception as e:
                registrar_error("abrir_carpeta_organizador", e)

    def _org_limpiar_texto(self, texto):
        if not texto: return ""
        texto = re.sub(r'[\(\[\{](video|official|lyrics|remastered|explicit|audio|hd|4k|ft|feat|prod).*?[\)\]\}]', '', texto, flags=re.IGNORECASE)
        texto = re.sub(r'\s+', ' ', texto)
        return texto.strip()

    def _org_obtener_codec_audio(self, ruta):
        ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
        ffprobe_bin = os.path.join(os.path.dirname(ffmpeg_bin), "ffprobe.exe") if os.name == "nt" else "ffprobe"
        
        comando = [
            ffprobe_bin if os.path.exists(ffprobe_bin) else "ffprobe",
            "-v", "error", "-select_streams", "a:0",
            "-show_entries", "stream=codec_name",
            "-of", "csv=p=0",
            ruta
        ]
        try:
            flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            resultado = subprocess.run(comando, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=flags)
            codec = resultado.stdout.decode("utf-8", errors="ignore").strip()
            return codec if codec else None
        except Exception:
            return None

    def _org_reparar_audio_video(self, ruta_entrada, ruta_salida):
        ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
        comando = [
            ffmpeg_bin, "-y", "-i", ruta_entrada,
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "192k",
            ruta_salida
        ]
        try:
            flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            resultado = subprocess.run(comando, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=flags)
            return resultado.returncode == 0
        except Exception:
            return False

    def _org_convertir_a_mp4(self, ruta_entrada, ruta_salida):
        ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
        comando = [
            ffmpeg_bin, "-y", "-i", ruta_entrada,
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k",
            ruta_salida
        ]
        try:
            flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            resultado = subprocess.run(comando, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=flags)
            return resultado.returncode == 0
        except Exception:
            return False

    def _org_convertir_a_mp3(self, ruta_entrada, ruta_salida, bitrate_kbps=192):
        ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
        comando = [
            ffmpeg_bin, "-y", "-i", ruta_entrada,
            "-vn", "-c:a", "libmp3lame", "-b:a", f"{bitrate_kbps}k",
            ruta_salida
        ]
        try:
            flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            resultado = subprocess.run(comando, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=flags)
            return resultado.returncode == 0
        except Exception:
            return False

    def _org_medir_loudness(self, ruta):
        ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

        comando = [
            ffmpeg_bin, "-i", ruta,
            "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
            "-f", "null", "-"
        ]
        try:
            resultado = subprocess.run(comando, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                        creationflags=flags, text=True, encoding="utf-8", errors="ignore")
            salida = resultado.stderr
            inicio = salida.rfind("{")
            fin = salida.rfind("}")
            if inicio == -1 or fin == -1:
                return None
            datos = json.loads(salida[inicio:fin + 1])
            return datos
        except Exception:
            return None

    def _org_normalizar_volumen(self, ruta_entrada, ruta_salida, medicion):
        ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

        filtro = (
            f"loudnorm=I=-16:TP=-1.5:LRA=11:"
            f"measured_I={medicion['input_i']}:"
            f"measured_TP={medicion['input_tp']}:"
            f"measured_LRA={medicion['input_lra']}:"
            f"measured_thresh={medicion['input_thresh']}:"
            f"offset={medicion.get('target_offset', 0)}:"
            f"linear=true:print_format=summary"
        )

        comando = [
            ffmpeg_bin, "-y", "-i", ruta_entrada,
            "-af", filtro,
            "-c:a", "libmp3lame", "-b:a", "256k",
            "-map_metadata", "0",
            ruta_salida
        ]
        try:
            resultado = subprocess.run(comando, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=flags)
            return resultado.returncode == 0
        except Exception:
            return False

    def _org_tiene_subtitulos(self, ruta_video):
        """True si el video ya tiene subtítulos, ya sea como archivo .srt/.vtt
        junto al video, o incrustados dentro del propio contenedor (MKV, etc)."""
        base = os.path.splitext(ruta_video)[0]
        if glob.glob(base + "*.srt") or glob.glob(base + "*.vtt"):
            return True

        ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
        ffprobe_bin = os.path.join(os.path.dirname(ffmpeg_bin), "ffprobe.exe") if os.name == "nt" else "ffprobe"
        comando = [
            ffprobe_bin if os.path.exists(ffprobe_bin) else "ffprobe",
            "-v", "error", "-select_streams", "s",
            "-show_entries", "stream=index",
            "-of", "csv=p=0",
            ruta_video
        ]
        try:
            flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            resultado = subprocess.run(comando, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=flags)
            salida = resultado.stdout.decode("utf-8", errors="ignore").strip()
            return bool(salida)
        except Exception:
            return False

    def _org_tiene_caratula(self, ruta):
        try:
            tags = ID3(ruta)
            return len(tags.getall("APIC")) > 0
        except ID3NoHeaderError:
            return False
        except Exception:
            return False

    def _org_buscar_release_id_musicbrainz(self, artista, titulo):
        artista_limpio = self._org_limpiar_texto(artista)
        titulo_limpio = self._org_limpiar_texto(titulo)
        try:
            query = f'artist:"{artista_limpio}" recording:"{titulo_limpio}"'
            resultado = musicbrainzngs.search_recordings(query=query, limit=4)
            if not resultado.get('recording-list'):
                resultado = musicbrainzngs.search_recordings(query=f'{artista_limpio} {titulo_limpio}', limit=4)

            if resultado.get('recording-list'):
                grabacion = resultado['recording-list'][0]
                if 'release-list' in grabacion:
                    for release in grabacion['release-list']:
                        return release['id']
        except Exception:
            pass
        return None

    def _org_descargar_caratula_coverart(self, release_id):
        urls_intentar = [
            f"https://coverartarchive.org/release/{release_id}/front-500",
            f"https://coverartarchive.org/release/{release_id}/front",
        ]
        for url in urls_intentar:
            try:
                peticion = urllib.request.Request(url, headers={"User-Agent": "CentroDeMedios_Organizador/1.0"})
                with urllib.request.urlopen(peticion, timeout=10) as respuesta:
                    return respuesta.read()
            except Exception:
                continue
        return None

    def _org_embeber_caratula(self, ruta, datos_imagen):
        try:
            try:
                tags = ID3(ruta)
            except ID3NoHeaderError:
                tags = ID3()

            tags.delall("APIC")
            tags.add(APIC(
                encoding=3,
                mime="image/jpeg",
                type=3,
                desc="Cover",
                data=datos_imagen
            ))
            tags.save(ruta)
            return True
        except Exception:
            return False

    def _org_buscar_fase1_musicbrainz(self, artista, titulo):
        pista, genero = None, None
        artista_id, release_id = None, None
        artista_limpio = self._org_limpiar_texto(artista)
        titulo_limpio = self._org_limpiar_texto(titulo)
        
        try:
            query = f'artist:"{artista_limpio}" recording:"{titulo_limpio}"'
            resultado = musicbrainzngs.search_recordings(query=query, limit=4)
            if not resultado.get('recording-list'):
                resultado = musicbrainzngs.search_recordings(query=f'{artista_limpio} {titulo_limpio}', limit=4)
                
            if resultado.get('recording-list'):
                grabacion = resultado['recording-list'][0]
                if 'artist-credit' in grabacion and grabacion['artist-credit']:
                    artista_id = grabacion['artist-credit'][0]['artist']['id']
                if 'tag-list' in grabacion and grabacion['tag-list']:
                    genero = grabacion['tag-list'][0]['name'].title()
                if 'release-list' in grabacion:
                    for release in grabacion['release-list']:
                        if not release_id: release_id = release['id']
                        if 'medium-list' in release and not pista:
                            for medium in release['medium-list']:
                                if 'track-list' in medium:
                                    pista = str(medium['track-list'][0]['number'])
                                    break
            
            if not genero and release_id:
                try:
                    d = musicbrainzngs.get_release_by_id(release_id, includes=["tags"])
                    if 'release' in d and 'tag-list' in d['release']:
                        genero = d['release']['tag-list'][0]['name'].title()
                except Exception: pass

            if not genero and artista_id:
                try:
                    d = musicbrainzngs.get_artist_by_id(artista_id, includes=["tags"])
                    if 'artist' in d and 'tag-list' in d['artist']:
                        genero = d['artist']['tag-list'][0]['name'].title()
                except Exception: pass
        except Exception: pass
        return pista, genero

    def _org_buscar_fase2_musicbrainz(self, artista, titulo):
        compositores = []
        artista_limpio = self._org_limpiar_texto(artista)
        titulo_limpio = self._org_limpiar_texto(titulo)
        roles_objetivo = ['writer', 'composer', 'lyricist']
        
        try:
            query = f'artist:"{artista_limpio}" recording:"{titulo_limpio}"'
            resultado = musicbrainzngs.search_recordings(query=query, limit=3)
            
            if not resultado.get('recording-list'):
                resultado = musicbrainzngs.search_recordings(query=f'{artista_limpio} {titulo_limpio}', limit=3)
                
            if resultado.get('recording-list'):
                rec_id = resultado['recording-list'][0]['id']
                rec_detalles = musicbrainzngs.get_recording_by_id(rec_id, includes=["work-rels", "artist-rels"])
                
                if 'recording' in rec_detalles:
                    if 'artist-relation-list' in rec_detalles['recording']:
                        for rel in rec_detalles['recording']['artist-relation-list']:
                            if rel['type'] in roles_objetivo:
                                compositores.append(rel['artist']['name'])
                    
                    if 'work-relation-list' in rec_detalles['recording']:
                        for work_rel in rec_detalles['recording']['work-relation-list']:
                            if 'work' in work_rel:
                                work_id = work_rel['work']['id']
                                time.sleep(0.5)
                                obra_detalles = musicbrainzngs.get_work_by_id(work_id, includes=["artist-rels"])
                                if 'work' in obra_detalles and 'artist-relation-list' in obra_detalles['work']:
                                    for rel in obra_detalles['work']['artist-relation-list']:
                                        if rel['type'] in roles_objetivo:
                                            compositores.append(rel['artist']['name'])

            if not compositores:
                query_obra = f'work:"{titulo_limpio}" artist:"{artista_limpio}"'
                res_obra = musicbrainzngs.search_works(query=query_obra, limit=3)
                if not res_obra.get('work-list'):
                    res_obra = musicbrainzngs.search_works(query=f'{titulo_limpio}', limit=3)
                    
                if res_obra.get('work-list'):
                    for obra in res_obra['work-list']:
                        if 'artist-relation-list' in obra:
                            for rel in obra['artist-relation-list']:
                                if rel['type'] in roles_objetivo:
                                    compositores.append(rel['artist']['name'])
                            if compositores: break
                            
        except Exception: pass
            
        if compositores:
            return ", ".join(list(set(compositores)))
        return None

    def _org_iniciar_hilo(self):
        self._org_aplicar_todo_sin_preguntar = False
        self.cancelar_organizador.clear()
        self.btn_iniciar_org.config(state="disabled")
        self.btn_cancelar_org.config(state="normal")
        self.combo_fase.config(state="disabled")
        threading.Thread(target=self._org_procesar_canciones, daemon=True).start()

    def _org_es_genero_valido(self, genero):
        if not genero: return False
        if genero.lower().strip() in ["music", "música", "musica", "unknown", "desconocido", "generic", "audio"]:
            return False
        return True

    def _org_confirmar_cambios(self, archivo, cambios):
        if not self.var_org_confirmar.get():
            return "aplicar"
        if getattr(self, "_org_aplicar_todo_sin_preguntar", False):
            return "aplicar"

        resultado = {"valor": "omitir"}
        evento = threading.Event()

        def mostrar_dialogo():
            ventana = tk.Toplevel(self.root)
            ventana.title("Confirmar cambios de metadatos")
            ventana.geometry("440x280")
            ventana.grab_set()

            ttk.Label(ventana, text=f'Cambios propuestos para:\n"{archivo}"', font=("Segoe UI", 10, "bold"),
                       justify="center", wraplength=400).pack(pady=(14, 10))

            frm_tabla = ttk.Frame(ventana)
            frm_tabla.pack(fill="both", expand=True, padx=18)

            for campo, anterior, nuevo in cambios:
                fila = ttk.Frame(frm_tabla)
                fila.pack(fill="x", pady=3)
                ttk.Label(fila, text=f"{campo}:", font=("Segoe UI", 9, "bold"), width=11, anchor="w").pack(side="left")
                texto_anterior = anterior if anterior else "(vacío)"
                ttk.Label(fila, text=f"{texto_anterior}  →  {nuevo}", font=("Segoe UI", 9),
                           anchor="w", wraplength=270, justify="left").pack(side="left", fill="x", expand=True)

            var_todo = ttk.BooleanVar(value=False)
            ttk.Checkbutton(ventana, text="Aplicar todo sin preguntar (resto del lote)", variable=var_todo,
                             bootstyle="round-toggle").pack(pady=(12, 8))

            frm_btns = ttk.Frame(ventana)
            frm_btns.pack(pady=(0, 14))

            def elegir(valor):
                if valor == "aplicar" and var_todo.get():
                    resultado["valor"] = "aplicar_todo"
                else:
                    resultado["valor"] = valor
                ventana.destroy()
                evento.set()

            ttk.Button(frm_btns, text="✓ Aplicar", bootstyle="success", cursor="hand2",
                       command=lambda: elegir("aplicar")).pack(side="left", padx=6)
            ttk.Button(frm_btns, text="✕ Omitir", bootstyle="secondary-outline", cursor="hand2",
                       command=lambda: elegir("omitir")).pack(side="left", padx=6)

        self.root.after(0, mostrar_dialogo)
        evento.wait()

        if resultado["valor"] == "aplicar_todo":
            self._org_aplicar_todo_sin_preguntar = True
            return "aplicar"
        return resultado["valor"]

    def _org_procesar_canciones(self):
        ruta = self.ruta_org_carpeta.get()
        fase_index = self.combo_fase.current()

        if fase_index == 0:
            self._org_procesar_conversion(ruta)
            return

        if fase_index == 3:
            self._org_procesar_normalizacion(ruta)
            return

        if fase_index == 4:
            self._org_procesar_caratulas(ruta)
            return

        if fase_index == 5:
            self._org_procesar_convertir_extensiones(ruta)
            return

        if fase_index == 6:
            self._org_procesar_fecha_creacion(ruta)
            return

        if fase_index == 7:
            self._org_procesar_letras(ruta)
            return

        if fase_index == 8:
            self._org_procesar_subtitulos(ruta)
            return

        archivos = [f for f in os.listdir(ruta) if f.lower().endswith('.mp3')]

        if not archivos:
            self.root.after(0, lambda: self._org_log("\n[!] Error: Carpeta vacía o sin archivos MP3 para metadatos."))
            self.root.after(0, lambda: self.btn_iniciar_org.config(state="normal"))
            self.root.after(0, lambda: self.combo_fase.config(state="readonly"))
            return
            
        total = len(archivos)
        self.root.after(0, lambda: self.progress_org.config(maximum=total, value=0))
        fase_nombre = "FASE 2: PISTAS Y GÉNEROS" if fase_index == 1 else "FASE 3: DETECCIÓN PROFUNDA DE COMPOSITORES"
        
        self.root.after(0, lambda: self._org_log(f"\n[SISTEMA] Ejecutando: {fase_nombre}"))
        self.root.after(0, lambda: self._org_log(f"[SISTEMA] Escaneando {total} archivos...\n" + "="*55))
        
        for i, archivo in enumerate(archivos):
            if self.cancelar_organizador.is_set():
                self.root.after(0, lambda: self._org_log("\n[SISTEMA] Proceso cancelado por el usuario."))
                break
            self.root.after(0, lambda a=archivo, idx=i: self._org_log(f"-> Archivo [{idx+1}/{total}]: {a}"))
            ruta_completa = os.path.join(ruta, archivo)
            
            try:
                audio = EasyID3(ruta_completa)
                artista = audio.get('artist', [None])[0]
                titulo = audio.get('title', [None])[0]
                
                if not artista or not titulo:
                    self.root.after(0, lambda: self._org_log("   [AVISO] Omitido: Sin etiquetas básicas de Artista o Título."))
                    self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
                    self.root.after(0, lambda: self._org_log("-" * 55))
                    continue
                
                if fase_index == 1:
                    pista_actual = audio.get('tracknumber', [None])[0]
                    genero_actual = audio.get('genre', [None])[0]
                    
                    if bool(pista_actual) and self._org_es_genero_valido(genero_actual):
                        self.root.after(0, lambda: self._org_log("   [OMITIDO] Ya posee metadatos completados."))
                        self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
                        self.root.after(0, lambda: self._org_log("-" * 55))
                        continue
                        
                    time.sleep(1.0)
                    nueva_pista, nuevo_genero = self._org_buscar_fase1_musicbrainz(artista, titulo)
                    cambios_propuestos = []

                    if not pista_actual and nueva_pista:
                        cambios_propuestos.append(("Pista", pista_actual, nueva_pista))
                    if not self._org_es_genero_valido(genero_actual) and nuevo_genero:
                        cambios_propuestos.append(("Género", genero_actual, nuevo_genero))

                    if not cambios_propuestos:
                        self.root.after(0, lambda: self._org_log("   [-] No se encontraron registros de pista/género."))
                    else:
                        decision = self._org_confirmar_cambios(archivo, cambios_propuestos)
                        if decision == "aplicar":
                            for campo, _, nuevo in cambios_propuestos:
                                if campo == "Pista":
                                    audio['tracknumber'] = nuevo
                                elif campo == "Género":
                                    audio['genre'] = nuevo
                            audio.save()
                            self.root.after(0, lambda: self._org_log("   [✓] Guardado correctamente."))
                        else:
                            self.root.after(0, lambda: self._org_log("   [-] Cambios omitidos por el usuario."))
                        
                elif fase_index == 2:
                    compositor_actual = audio.get('composer', [None])[0]
                    
                    if compositor_actual:
                        self.root.after(0, lambda ca=compositor_actual: self._org_log(f"   [OMITIDO] Ya tiene compositor: {ca}"))
                        self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
                        self.root.after(0, lambda: self._org_log("-" * 55))
                        continue
                        
                    time.sleep(1.2)
                    nuevo_compositor = self._org_buscar_fase2_musicbrainz(artista, titulo)
                    
                    if nuevo_compositor:
                        decision = self._org_confirmar_cambios(archivo, [("Compositor", compositor_actual, nuevo_compositor)])
                        if decision == "aplicar":
                            audio['composer'] = nuevo_compositor
                            audio.save()
                            self.root.after(0, lambda nc=nuevo_compositor: self._org_log(f"   [+] Escritor/Compositor: {nc}"))
                            self.root.after(0, lambda: self._org_log("   [✓] Metadato inyectado."))
                        else:
                            self.root.after(0, lambda: self._org_log("   [-] Cambio omitido por el usuario."))
                    else:
                        self.root.after(0, lambda: self._org_log("   [-] Sin registros de autoría encontrados."))
                        
            except Exception as e:
                self.root.after(0, lambda err=e: self._org_log(f"   [ERROR] Error procesando archivo: {err}"))
                
            self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
            self.root.after(0, lambda: self._org_log("-" * 55))
            
        self.root.after(0, lambda: self._org_log(f"\n=== [SISTEMA] ¡{fase_nombre} FINALIZADA! ==="))
        self.root.after(0, lambda: messagebox.showinfo("Completado", f"Proceso finalizado con éxito."))
        self.root.after(0, self._org_preguntar_abrir_carpeta)
        self.root.after(0, lambda: self.btn_iniciar_org.config(state="normal"))
        self.root.after(0, lambda: self.combo_fase.config(state="readonly"))

    def _org_procesar_conversion(self, ruta):
        archivos = [f for f in os.listdir(ruta) if f.lower().endswith(EXTENSIONES_CONVERTIBLES)]

        if not archivos:
            self.root.after(0, lambda: self._org_log("\n[!] No se encontraron archivos de video convertibles."))
            self.root.after(0, lambda: self.btn_iniciar_org.config(state="normal"))
            self.root.after(0, lambda: self.combo_fase.config(state="readonly"))
            return

        total = len(archivos)
        self.root.after(0, lambda: self.progress_org.config(maximum=total, value=0))
        self.root.after(0, lambda: self._org_log(f"\n[SISTEMA] FASE 1: REPARACIÓN DE AUDIO EN VIDEOS"))
        self.root.after(0, lambda: self._org_log(f"[SISTEMA] Escaneando {total} archivos...\n" + "="*55))

        convertidos = 0
        omitidos = 0
        
        for i, archivo in enumerate(archivos):
            if self.cancelar_organizador.is_set():
                self.root.after(0, lambda: self._org_log("\n[SISTEMA] Proceso cancelado por el usuario."))
                break
            if archivo.endswith("_win.mp4"):
                continue

            self.root.after(0, lambda a=archivo, idx=i: self._org_log(f"-> Archivo [{idx+1}/{total}]: {a}"))
            ruta_entrada = os.path.join(ruta, archivo)
            nombre_base = os.path.splitext(archivo)[0]
            ruta_salida = os.path.join(ruta, nombre_base + "_win.mp4")

            codec_actual = self._org_obtener_codec_audio(ruta_entrada)

            if codec_actual in CODECS_AUDIO_COMPATIBLES:
                self.root.after(0, lambda ca=codec_actual: self._org_log(f"   [OMITIDO] El audio ya es compatible ({ca})."))
                omitidos += 1
                self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
                self.root.after(0, lambda: self._org_log("-" * 55))
                continue

            if os.path.exists(ruta_salida):
                self.root.after(0, lambda: self._org_log("   [OMITIDO] Ya existe versión de salida."))
                omitidos += 1
                self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
                self.root.after(0, lambda: self._org_log("-" * 55))
                continue

            self.root.after(0, lambda ca=codec_actual: self._org_log(f"   [i] Audio detectado: {ca or 'desconocido'} -> convirtiendo a AAC..."))
            exito = self._org_reparar_audio_video(ruta_entrada, ruta_salida)
            
            if exito:
                try:
                    os.remove(ruta_entrada)
                    os.rename(ruta_salida, ruta_entrada)
                    self.root.after(0, lambda a=archivo: self._org_log(f"   [✓] Reparado y Reemplazado con éxito: {a}"))
                    convertidos += 1
                except Exception as e:
                    self.root.after(0, lambda err=e: self._org_log(f"   [AVISO] Se convirtió pero falló el reemplazo: {err}"))
            else:
                self.root.after(0, lambda: self._org_log("   [ERROR] Falló la conversión con ffmpeg."))

            self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
            self.root.after(0, lambda: self._org_log("-" * 55))

        self.root.after(0, lambda c=convertidos, o=omitidos: self._org_log(f"\n=== [SISTEMA] ¡FINALIZADO! ({c} convertidos, {o} omitidos) ==="))
        self.root.after(0, lambda c=convertidos, o=omitidos: messagebox.showinfo("Completado", f"Se repararon {c} videos. Omitidos {o}."))
        self.root.after(0, self._org_preguntar_abrir_carpeta)
        self.root.after(0, lambda: self.btn_iniciar_org.config(state="normal"))
        self.root.after(0, lambda: self.combo_fase.config(state="readonly"))

    def _org_procesar_normalizacion(self, ruta):
        archivos = [f for f in os.listdir(ruta) if f.lower().endswith('.mp3') and not f.endswith('_norm.mp3')]

        if not archivos:
            self.root.after(0, lambda: self._org_log("\n[!] No se encontraron archivos MP3 para normalizar."))
            self.root.after(0, lambda: self.btn_iniciar_org.config(state="normal"))
            self.root.after(0, lambda: self.combo_fase.config(state="readonly"))
            return

        total = len(archivos)
        self.root.after(0, lambda: self.progress_org.config(maximum=total, value=0))
        self.root.after(0, lambda: self._org_log(f"\n[SISTEMA] FASE 4: NORMALIZACIÓN DE VOLUMEN (-16 LUFS)"))
        self.root.after(0, lambda: self._org_log(f"[SISTEMA] Escaneando {total} archivos...\n" + "="*55))

        normalizados = 0
        omitidos = 0
        fallidos = 0

        for i, archivo in enumerate(archivos):
            if self.cancelar_organizador.is_set():
                self.root.after(0, lambda: self._org_log("\n[SISTEMA] Proceso cancelado por el usuario."))
                break
            self.root.after(0, lambda a=archivo, idx=i: self._org_log(f"-> Archivo [{idx+1}/{total}]: {a}"))
            ruta_entrada = os.path.join(ruta, archivo)
            nombre_base = os.path.splitext(archivo)[0]
            ruta_temp = os.path.join(ruta, nombre_base + "_norm.mp3")

            self.root.after(0, lambda: self._org_log("   [i] Midiendo loudness..."))
            medicion = self._org_medir_loudness(ruta_entrada)

            if not medicion:
                self.root.after(0, lambda: self._org_log("   [ERROR] No se pudo medir el volumen (archivo dañado o formato no soportado)."))
                fallidos += 1
                self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
                self.root.after(0, lambda: self._org_log("-" * 55))
                continue

            try:
                loudness_actual = float(medicion.get("input_i", 0))
            except (ValueError, TypeError):
                loudness_actual = -16.0

            if abs(loudness_actual - (-16.0)) < 0.5:
                self.root.after(0, lambda li=loudness_actual: self._org_log(f"   [OMITIDO] Ya está en el rango objetivo ({li:.1f} LUFS)."))
                omitidos += 1
                self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
                self.root.after(0, lambda: self._org_log("-" * 55))
                continue

            self.root.after(0, lambda li=loudness_actual: self._org_log(f"   [i] Volumen actual: {li:.1f} LUFS -> ajustando a -16.0 LUFS..."))
            exito = self._org_normalizar_volumen(ruta_entrada, ruta_temp, medicion)

            if exito and os.path.exists(ruta_temp) and os.path.getsize(ruta_temp) > 0:
                try:
                    os.remove(ruta_entrada)
                    os.rename(ruta_temp, ruta_entrada)
                    self.root.after(0, lambda: self._org_log("   [✓] Volumen normalizado con éxito."))
                    normalizados += 1
                except Exception as e:
                    self.root.after(0, lambda err=e: self._org_log(f"   [AVISO] Se normalizó pero falló el reemplazo: {err}"))
                    fallidos += 1
            else:
                self.root.after(0, lambda: self._org_log("   [ERROR] Falló la normalización con ffmpeg."))
                fallidos += 1
                if os.path.exists(ruta_temp):
                    try:
                        os.remove(ruta_temp)
                    except Exception:
                        pass

            self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
            self.root.after(0, lambda: self._org_log("-" * 55))

        self.root.after(0, lambda n=normalizados, o=omitidos, f=fallidos: self._org_log(
            f"\n=== [SISTEMA] ¡FINALIZADO! ({n} normalizados, {o} omitidos, {f} fallidos) ==="))
        self.root.after(0, lambda n=normalizados, o=omitidos, f=fallidos: messagebox.showinfo(
            "Completado", f"Se normalizaron {n} canciones.\nOmitidas: {o}\nFallidas: {f}"))
        self.root.after(0, self._org_preguntar_abrir_carpeta)
        self.root.after(0, lambda: self.btn_iniciar_org.config(state="normal"))
        self.root.after(0, lambda: self.combo_fase.config(state="readonly"))

    def _org_procesar_caratulas(self, ruta):
        archivos = [f for f in os.listdir(ruta) if f.lower().endswith('.mp3')]

        if not archivos:
            self.root.after(0, lambda: self._org_log("\n[!] No se encontraron archivos MP3."))
            self.root.after(0, lambda: self.btn_iniciar_org.config(state="normal"))
            self.root.after(0, lambda: self.combo_fase.config(state="readonly"))
            return

        total = len(archivos)
        self.root.after(0, lambda: self.progress_org.config(maximum=total, value=0))
        self.root.after(0, lambda: self._org_log(f"\n[SISTEMA] FASE 5: DESCARGA DE CARÁTULAS FALTANTES"))
        self.root.after(0, lambda: self._org_log(f"[SISTEMA] Escaneando {total} archivos...\n" + "="*55))

        agregadas = 0
        omitidas = 0
        sin_resultado = 0

        for i, archivo in enumerate(archivos):
            if self.cancelar_organizador.is_set():
                self.root.after(0, lambda: self._org_log("\n[SISTEMA] Proceso cancelado por el usuario."))
                break
            self.root.after(0, lambda a=archivo, idx=i: self._org_log(f"-> Archivo [{idx+1}/{total}]: {a}"))
            ruta_completa = os.path.join(ruta, archivo)

            if self._org_tiene_caratula(ruta_completa):
                self.root.after(0, lambda: self._org_log("   [OMITIDO] Ya tiene carátula embebida."))
                omitidas += 1
                self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
                self.root.after(0, lambda: self._org_log("-" * 55))
                continue

            try:
                audio = EasyID3(ruta_completa)
                artista = audio.get('artist', [None])[0]
                titulo = audio.get('title', [None])[0]
            except Exception:
                artista = titulo = None

            if not artista or not titulo:
                self.root.after(0, lambda: self._org_log("   [AVISO] Omitido: Sin etiquetas básicas de Artista o Título."))
                sin_resultado += 1
                self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
                self.root.after(0, lambda: self._org_log("-" * 55))
                continue

            time.sleep(1.0)
            self.root.after(0, lambda: self._org_log("   [i] Buscando release en MusicBrainz..."))
            release_id = self._org_buscar_release_id_musicbrainz(artista, titulo)

            if not release_id:
                self.root.after(0, lambda: self._org_log("   [-] No se encontró release asociado."))
                sin_resultado += 1
                self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
                self.root.after(0, lambda: self._org_log("-" * 55))
                continue

            self.root.after(0, lambda: self._org_log("   [i] Descargando carátula desde Cover Art Archive..."))
            datos_imagen = self._org_descargar_caratula_coverart(release_id)

            if not datos_imagen:
                self.root.after(0, lambda: self._org_log("   [-] Sin carátula disponible en Cover Art Archive."))
                sin_resultado += 1
                self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
                self.root.after(0, lambda: self._org_log("-" * 55))
                continue

            if self._org_embeber_caratula(ruta_completa, datos_imagen):
                self.root.after(0, lambda: self._org_log("   [✓] Carátula inyectada correctamente."))
                agregadas += 1
            else:
                self.root.after(0, lambda: self._org_log("   [ERROR] Falló al escribir la carátula en el archivo."))
                sin_resultado += 1

            self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
            self.root.after(0, lambda: self._org_log("-" * 55))

        self.root.after(0, lambda a=agregadas, o=omitidas, s=sin_resultado: self._org_log(
            f"\n=== [SISTEMA] ¡FINALIZADO! ({a} agregadas, {o} omitidas, {s} sin resultado) ==="))
        self.root.after(0, lambda a=agregadas, o=omitidas, s=sin_resultado: messagebox.showinfo(
            "Completado", f"Carátulas agregadas: {a}\nOmitidas (ya tenían): {o}\nSin resultado: {s}"))
        self.root.after(0, self._org_preguntar_abrir_carpeta)
        self.root.after(0, lambda: self.btn_iniciar_org.config(state="normal"))
        self.root.after(0, lambda: self.combo_fase.config(state="readonly"))

    def _org_parsear_fecha_tag(self, texto):
        """Interpreta el valor de la etiqueta 'Fecha' del MP3, que puede venir
        como 'YYYY-MM-DD', 'YYYYMMDD', 'YYYY-MM' o solo 'YYYY'."""
        if not texto:
            return None
        texto = texto.strip()
        for formato in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d", "%Y-%m", "%Y%m%d", "%Y"):
            try:
                return datetime.datetime.strptime(texto, formato)
            except ValueError:
                continue
        return None

    def _org_procesar_fecha_creacion(self, ruta):
        archivos = [f for f in os.listdir(ruta) if f.lower().endswith('.mp3')]

        if not archivos:
            self.root.after(0, lambda: self._org_log("\n[!] No se encontraron archivos MP3."))
            self.root.after(0, lambda: self.btn_iniciar_org.config(state="normal"))
            self.root.after(0, lambda: self.combo_fase.config(state="readonly"))
            return

        total = len(archivos)
        self.root.after(0, lambda: self.progress_org.config(maximum=total, value=0))
        self.root.after(0, lambda: self._org_log(f"\n[SISTEMA] FASE 7: AJUSTAR FECHA DEL ARCHIVO"))
        self.root.after(0, lambda: self._org_log(f"[SISTEMA] Escaneando {total} archivos...\n" + "="*55))

        ajustados = 0
        sin_fecha = 0
        fallidos = 0

        for i, archivo in enumerate(archivos):
            if self.cancelar_organizador.is_set():
                self.root.after(0, lambda: self._org_log("\n[SISTEMA] Proceso cancelado por el usuario."))
                break
            self.root.after(0, lambda a=archivo, idx=i: self._org_log(f"-> Archivo [{idx+1}/{total}]: {a}"))
            ruta_completa = os.path.join(ruta, archivo)

            try:
                audio = EasyID3(ruta_completa)
                fecha_tag = audio.get('date', [None])[0]
            except Exception:
                fecha_tag = None

            fecha_dt = self._org_parsear_fecha_tag(fecha_tag)

            if not fecha_dt:
                self.root.after(0, lambda: self._org_log("   [AVISO] Sin etiqueta de fecha válida, se omite."))
                sin_fecha += 1
                self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
                self.root.after(0, lambda: self._org_log("-" * 55))
                continue

            try:
                self._establecer_fecha_creacion_desde_datetime(ruta_completa, fecha_dt)
                self.root.after(0, lambda fd=fecha_dt: self._org_log(f"   [✓] Fecha del archivo ajustada a {fd.strftime('%Y-%m-%d')}."))
                ajustados += 1
            except Exception as e:
                self.root.after(0, lambda err=e: self._org_log(f"   [ERROR] No se pudo ajustar la fecha: {err}"))
                fallidos += 1

            self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
            self.root.after(0, lambda: self._org_log("-" * 55))

        self.root.after(0, lambda a=ajustados, s=sin_fecha, f=fallidos: self._org_log(
            f"\n=== [SISTEMA] ¡FINALIZADO! ({a} ajustados, {s} sin fecha, {f} fallidos) ==="))
        self.root.after(0, lambda a=ajustados, s=sin_fecha, f=fallidos: messagebox.showinfo(
            "Completado", f"Fechas ajustadas: {a}\nSin etiqueta de fecha: {s}\nFallidos: {f}"))
        self.root.after(0, lambda: self.btn_iniciar_org.config(state="normal"))
        self.root.after(0, lambda: self.combo_fase.config(state="readonly"))

    def _org_procesar_letras(self, ruta):
        archivos = [f for f in os.listdir(ruta) if f.lower().endswith('.mp3')]
        pendientes = [f for f in archivos
                      if not os.path.exists(os.path.join(ruta, os.path.splitext(f)[0] + ".lrc"))]

        if not pendientes:
            self.root.after(0, lambda: self._org_log("\n[!] No hay archivos MP3 sin letras (.lrc) pendientes."))
            self.root.after(0, lambda: self.btn_iniciar_org.config(state="normal"))
            self.root.after(0, lambda: self.combo_fase.config(state="readonly"))
            return

        total = len(pendientes)
        self.root.after(0, lambda: self.progress_org.config(maximum=total, value=0))
        self.root.after(0, lambda: self._org_log(f"\n[SISTEMA] FASE 8: BÚSQUEDA DE LETRAS (.lrc)"))
        self.root.after(0, lambda: self._org_log(f"[SISTEMA] Escaneando {total} archivos...\n" + "="*55))

        encontradas = 0
        sin_resultado = 0

        for i, archivo in enumerate(pendientes):
            if self.cancelar_organizador.is_set():
                self.root.after(0, lambda: self._org_log("\n[SISTEMA] Proceso cancelado por el usuario."))
                break
            self.root.after(0, lambda a=archivo, idx=i: self._org_log(f"-> Archivo [{idx+1}/{total}]: {a}"))
            ruta_completa = os.path.join(ruta, archivo)

            try:
                audio = EasyID3(ruta_completa)
                artista = audio.get('artist', [None])[0]
                titulo = audio.get('title', [None])[0]
            except Exception:
                artista = titulo = None

            if not titulo:
                titulo = os.path.splitext(archivo)[0]

            try:
                consulta = f"{titulo} {artista}" if artista else titulo
                self.root.after(0, lambda: self._org_log("   [i] Buscando letras sincronizadas..."))
                letras = syncedlyrics.search(self._limpiar_titulo_busqueda(consulta)) or syncedlyrics.search(consulta)
            except Exception:
                letras = None

            if letras:
                try:
                    base = os.path.splitext(archivo)[0]
                    with open(os.path.join(ruta, base + ".lrc"), "w", encoding="utf-8") as f_lrc:
                        f_lrc.write(letras)
                    self.root.after(0, lambda: self._org_log("   [✓] Letras guardadas correctamente."))
                    encontradas += 1
                except Exception as e:
                    self.root.after(0, lambda err=e: self._org_log(f"   [ERROR] No se pudo guardar el archivo .lrc: {err}"))
                    sin_resultado += 1
            else:
                self.root.after(0, lambda: self._org_log("   [-] No se encontraron letras para esta canción."))
                sin_resultado += 1

            self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
            self.root.after(0, lambda: self._org_log("-" * 55))

        self.root.after(0, lambda e=encontradas, s=sin_resultado: self._org_log(
            f"\n=== [SISTEMA] ¡FINALIZADO! ({e} con letras, {s} sin resultado) ==="))
        self.root.after(0, lambda e=encontradas, s=sin_resultado: messagebox.showinfo(
            "Completado", f"Letras encontradas: {e}\nSin resultado: {s}"))
        self.root.after(0, self._org_preguntar_abrir_carpeta)
        self.root.after(0, lambda: self.btn_iniciar_org.config(state="normal"))
        self.root.after(0, lambda: self.combo_fase.config(state="readonly"))

    def _org_procesar_subtitulos(self, ruta):
        archivos = [f for f in os.listdir(ruta) if f.lower().endswith(EXTENSIONES_CONVERTIBLES)]

        if not archivos:
            self.root.after(0, lambda: self._org_log("\n[!] No se encontraron archivos de video en la carpeta."))
            self.root.after(0, lambda: self.btn_iniciar_org.config(state="normal"))
            self.root.after(0, lambda: self.combo_fase.config(state="readonly"))
            return

        total = len(archivos)
        self.root.after(0, lambda: self.progress_org.config(maximum=total, value=0))
        self.root.after(0, lambda: self._org_log(f"\n[SISTEMA] FASE 9: BÚSQUEDA DE SUBTÍTULOS OFICIALES (.srt)"))
        self.root.after(0, lambda: self._org_log(f"[SISTEMA] Escaneando {total} archivos...\n" + "="*55))
        self.root.after(0, lambda: self._org_log("[SISTEMA] Se buscará el video original en YouTube por título.\n" + "="*55))

        encontrados = 0
        omitidos = 0
        sin_resultado = 0
        idiomas_sub = [x.strip() for x in self.idioma_subtitulos.split(',') if x.strip()] or ['es']

        for i, archivo in enumerate(archivos):
            if self.cancelar_organizador.is_set():
                self.root.after(0, lambda: self._org_log("\n[SISTEMA] Proceso cancelado por el usuario."))
                break
            self.root.after(0, lambda a=archivo, idx=i: self._org_log(f"-> Archivo [{idx+1}/{total}]: {a}"))
            ruta_video_completa = os.path.join(ruta, archivo)

            if self._org_tiene_subtitulos(ruta_video_completa):
                self.root.after(0, lambda: self._org_log("   [OMITIDO] El video ya tiene subtítulos (archivo o incrustados)."))
                omitidos += 1
                self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
                self.root.after(0, lambda: self._org_log("-" * 55))
                continue

            base = os.path.splitext(archivo)[0]
            consulta = self._limpiar_titulo_busqueda(base)

            try:
                self.root.after(0, lambda c=consulta: self._org_log(f"   [i] Buscando video de origen: \"{c}\"..."))
                info = ytdlp_extraer_info(f"ytsearch1:{consulta}")
                entradas = info.get('entries') if info.get('_type') == 'playlist' else [info]
                if not entradas or not entradas[0]:
                    raise RuntimeError("Sin resultados de búsqueda.")
                url_encontrada = entradas[0].get('webpage_url') or entradas[0].get('url')
                if not url_encontrada:
                    raise RuntimeError("No se pudo determinar la URL del video encontrado.")
            except Exception as e:
                detalle_error = str(e)[:200]
                self.root.after(0, lambda d=detalle_error: self._org_log(f"   [-] No se encontró video de origen. Detalle: {d}"))
                sin_resultado += 1
                self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
                self.root.after(0, lambda: self._org_log("-" * 55))
                continue

            nombre_limpio_sub = "".join(c for c in base if c.isalnum() or c in " -_").strip()
            try:
                self.root.after(0, lambda: self._org_log("   [i] Consultando pista de subtítulos original del video..."))
                info_subs = ytdlp_extraer_info(url_encontrada)
                subs_disponibles = info_subs.get('subtitles') or {}

                if not subs_disponibles:
                    raise RuntimeError("el video no tiene subtítulos oficiales publicados por el canal.")

                idioma_original = info_subs.get('language')
                if idioma_original and idioma_original in subs_disponibles:
                    idioma_elegido = idioma_original
                else:
                    idioma_elegido = next(iter(subs_disponibles))

                self.root.after(0, lambda idi=idioma_elegido: self._org_log(f"   [i] Descargando pista original ({idi})..."))
                subprocess.run(
                    [
                        *YTDLP_CMD, "--no-warnings", "--skip-download",
                        "--write-subs",
                        "--sub-langs", idioma_elegido, "--sub-format", "vtt",
                        "-o", os.path.join(ruta, f'{nombre_limpio_sub}.%(ext)s'),
                        url_encontrada,
                    ],
                    capture_output=True, text=True, timeout=60, creationflags=_FLAGS_SIN_VENTANA
                )
                vtts = glob.glob(os.path.join(ruta, f'{nombre_limpio_sub}*.vtt'))
                if not vtts:
                    raise RuntimeError("no se pudo descargar la pista de subtítulos encontrada.")

                ruta_vtt = vtts[0]
                ruta_srt = os.path.join(ruta, nombre_limpio_sub + ".srt")
                self._vtt_a_srt(ruta_vtt, ruta_srt)
                for extra in vtts:
                    os.remove(extra)

                self.root.after(0, lambda: self._org_log("   [✓] Subtítulos descargados y convertidos a .srt."))
                encontrados += 1
            except Exception as e:
                self.root.after(0, lambda err=e: self._org_log(f"   [-] Sin subtítulos disponibles: {err}"))
                sin_resultado += 1

            self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
            self.root.after(0, lambda: self._org_log("-" * 55))

        self.root.after(0, lambda e=encontrados, o=omitidos, s=sin_resultado: self._org_log(
            f"\n=== [SISTEMA] ¡FINALIZADO! ({e} descargados, {o} omitidos, {s} sin resultado) ==="))
        self.root.after(0, lambda e=encontrados, o=omitidos, s=sin_resultado: messagebox.showinfo(
            "Completado", f"Subtítulos descargados: {e}\nYa tenían subtítulos: {o}\nSin resultado: {s}"))
        self.root.after(0, self._org_preguntar_abrir_carpeta)
        self.root.after(0, lambda: self.btn_iniciar_org.config(state="normal"))
        self.root.after(0, lambda: self.combo_fase.config(state="readonly"))

    def _org_preguntar_tipo_conversion(self):
        resultado = {"valor": "cancelar"}
        evento = threading.Event()

        def mostrar_dialogo():
            ventana = tk.Toplevel(self.root)
            ventana.title("Convertir extensiones")
            ventana.geometry("380x200")
            ventana.grab_set()

            ttk.Label(ventana, text="¿Qué quieres convertir?", font=("Segoe UI", 10, "bold"),
                       justify="center").pack(pady=(20, 14))

            frm_btns = ttk.Frame(ventana)
            frm_btns.pack(pady=(0, 10))

            def elegir(valor):
                resultado["valor"] = valor
                ventana.destroy()
                evento.set()

            ttk.Button(frm_btns, text="🎬 Solo Video → MP4", bootstyle="primary",
                       command=lambda: elegir("video")).pack(fill="x", pady=3, padx=20)
            ttk.Button(frm_btns, text="🎵 Solo Audio → MP3", bootstyle="primary",
                       command=lambda: elegir("audio")).pack(fill="x", pady=3, padx=20)
            ttk.Button(frm_btns, text="🔁 Ambos", bootstyle="secondary",
                       command=lambda: elegir("ambos")).pack(fill="x", pady=3, padx=20)
            ttk.Button(frm_btns, text="✕ Cancelar", bootstyle="danger-outline",
                       command=lambda: elegir("cancelar")).pack(fill="x", pady=3, padx=20)

        self.root.after(0, mostrar_dialogo)
        evento.wait()
        return resultado["valor"]

    def _org_procesar_convertir_extensiones(self, ruta):
        tipo_elegido = self._org_preguntar_tipo_conversion()

        if tipo_elegido == "cancelar":
            self.root.after(0, lambda: self._org_log("\n[SISTEMA] Conversión cancelada por el usuario."))
            self.root.after(0, lambda: self.btn_iniciar_org.config(state="normal"))
            self.root.after(0, lambda: self.combo_fase.config(state="readonly"))
            return

        archivos_video = []
        archivos_audio = []

        if tipo_elegido in ("video", "ambos"):
            archivos_video = [f for f in os.listdir(ruta)
                               if f.lower().endswith(EXTENSIONES_CONVERTIBLES) and not f.lower().endswith('.mp4')]

        if tipo_elegido in ("audio", "ambos"):
            archivos_audio = [f for f in os.listdir(ruta)
                               if f.lower().endswith(EXTENSIONES_AUDIO_CONVERTIBLES)]

        archivos = [(f, 'video') for f in archivos_video] + [(f, 'audio') for f in archivos_audio]

        if not archivos:
            self.root.after(0, lambda: self._org_log("\n[!] No se encontraron archivos para convertir a MP4/MP3."))
            self.root.after(0, lambda: self.btn_iniciar_org.config(state="normal"))
            self.root.after(0, lambda: self.combo_fase.config(state="readonly"))
            return

        total = len(archivos)
        self.root.after(0, lambda: self.progress_org.config(maximum=total, value=0))
        self.root.after(0, lambda: self._org_log(f"\n[SISTEMA] FASE 6: CONVERTIR A MP4 / MP3"))
        self.root.after(0, lambda: self._org_log(f"[SISTEMA] Escaneando {total} archivos...\n" + "="*55))

        convertidos = 0
        fallidos = 0

        for i, (archivo, tipo) in enumerate(archivos):
            if self.cancelar_organizador.is_set():
                self.root.after(0, lambda: self._org_log("\n[SISTEMA] Proceso cancelado por el usuario."))
                break
            self.root.after(0, lambda a=archivo, idx=i: self._org_log(f"-> Archivo [{idx+1}/{total}]: {a}"))
            ruta_entrada = os.path.join(ruta, archivo)
            nombre_base = os.path.splitext(archivo)[0]

            if tipo == 'video':
                ruta_salida = self._ruta_sin_colision(os.path.join(ruta, nombre_base + ".mp4"))
                self.root.after(0, lambda: self._org_log("   [i] Convirtiendo video a MP4..."))
                exito = self._org_convertir_a_mp4(ruta_entrada, ruta_salida)
            else:
                ruta_salida = self._ruta_sin_colision(os.path.join(ruta, nombre_base + ".mp3"))
                self.root.after(0, lambda: self._org_log("   [i] Convirtiendo audio a MP3..."))
                exito = self._org_convertir_a_mp3(ruta_entrada, ruta_salida)

            if exito:
                try:
                    os.remove(ruta_entrada)
                    self.root.after(0, lambda a=archivo: self._org_log(f"   [✓] Convertido con éxito: {a}"))
                    convertidos += 1
                except Exception as e:
                    self.root.after(0, lambda err=e: self._org_log(f"   [AVISO] Se convirtió pero no se pudo borrar el original: {err}"))
                    convertidos += 1
            else:
                self.root.after(0, lambda: self._org_log("   [ERROR] Falló la conversión con ffmpeg."))
                fallidos += 1

            self.root.after(0, lambda idx=i: self.progress_org.config(value=idx+1))
            self.root.after(0, lambda: self._org_log("-" * 55))

        self.root.after(0, lambda c=convertidos, f=fallidos: self._org_log(
            f"\n=== [SISTEMA] ¡FINALIZADO! ({c} convertidos, {f} fallidos) ==="))
        self.root.after(0, lambda c=convertidos, f=fallidos: messagebox.showinfo(
            "Completado", f"Se convirtieron {c} archivos. Fallidos: {f}."))
        self.root.after(0, self._org_preguntar_abrir_carpeta)
        self.root.after(0, lambda: self.btn_iniciar_org.config(state="normal"))
        self.root.after(0, lambda: self.combo_fase.config(state="readonly"))

    # -------------------------------------------------------------
    # RESTO DE LÓGICA DEL DESCARGADOR
    # -------------------------------------------------------------
    def _toggle_calidad(self):
        if self.tipo_descarga.get() == "video":
            valores = ["🔄 Automática (recomendada)", "4K (2160p)", "2K (1440p)", "1080p", "720p", "Mejor disponible"]
            self.combo_calidad['values'] = valores
            guardada = getattr(self, "_calidad_guardada", None)
            self.combo_calidad.set(guardada if guardada in valores else "🔄 Automática (recomendada)")
            self.btn_descargar.config(text="⬇ Descargar Video")
            self.chk_letras.pack_forget()
            formatos = ["MP4", "MKV", "WEBM"]
            self.combo_formato['values'] = formatos
            formato = getattr(self, "_formato_guardado", None)
            self.combo_formato.set(formato if formato in formatos else "MP4")
            if hasattr(self, "lbl_ayuda_calidad"):
                self.lbl_ayuda_calidad.pack(anchor="w", pady=(2, 0))
        else:
            valores = ["320 kbps (Máxima)", "192 kbps (Estándar)", "128 kbps (Básica)"]
            self.combo_calidad['values'] = valores
            self.combo_calidad.set("192 kbps (Estándar)")
            self.btn_descargar.config(text="⬇ Descargar Audio")
            self.chk_letras.pack(anchor="w", pady=(0, 4))
            formatos = ["MP3", "WAV", "OGG"]
            self.combo_formato['values'] = formatos
            formato = getattr(self, "_formato_guardado", None)
            self.combo_formato.set(formato if formato in formatos else "MP3")
            if hasattr(self, "lbl_ayuda_calidad"):
                self.lbl_ayuda_calidad.pack_forget()

    def _toggle_frm_recorte(self):
        if self.recortar_clip.get():
            self.frm_recorte.pack(fill="x", pady=(0, 4))
        else:
            self.frm_recorte.pack_forget()

    def al_soltar_enlace(self, evento):
        texto_soltado = evento.data.strip().strip("{}")
        contenido_actual = self.entry_url.get("1.0", "end").strip()
        if contenido_actual:
            self.entry_url.insert("end", "\n" + texto_soltado)
        else:
            self.entry_url.insert("1.0", texto_soltado)

        self._ajustar_altura_entry_url()
        self.mostrar_previsualizacion()
        self.validar_entrada()

    def es_playlist(self, url):
        """Devuelve (True/False, info). Si falla el análisis devuelve (None, None)
        para no confundir un error con 'no es playlist'."""
        try:
            info = ytdlp_extraer_info(url, args_extra=["--flat-playlist"], timeout=180)
            return info.get('_type') == 'playlist', info
        except Exception as e:
            registrar_error("es_playlist", e)
            return None, None

    def solicitar_cancelacion(self):
        self.cancelar_descarga.set()
        self.lbl_estado.config(text="Cancelando...")
        self.btn_cancelar.config(state="disabled")
        self._log_contextual("Cancelación solicitada por el usuario.")

    def _pausar_reanudar_descarga(self):
        if psutil is None:
            messagebox.showwarning("Función no disponible", "Instala 'psutil' para poder pausar descargas.")
            return
        if not self._proceso_pid_actual:
            return
        try:
            proc = psutil.Process(self._proceso_pid_actual)
        except Exception:
            return

        if not self.pausar_descarga.is_set():
            try:
                proc.suspend()
                self.pausar_descarga.set()
                self.btn_pausar.config(text="▶ Reanudar")
                self.lbl_estado.config(text="Descarga en pausa")
                self._log_contextual("Descarga pausada por el usuario.")
            except Exception as e:
                registrar_error("pausar_descarga", e)
        else:
            try:
                proc.resume()
                self.pausar_descarga.clear()
                self.btn_pausar.config(text="⏸ Pausar")
                self.lbl_estado.config(text="Descarga reanudada")
                self._log_contextual("Descarga reanudada por el usuario.")
            except Exception as e:
                registrar_error("reanudar_descarga", e)

    def verificar_portapapeles(self):
        try:
            contenido = self.root.clipboard_get().strip()
        except Exception:
            return

        if "\n" in contenido or len(contenido) > 300 or not self.es_url_youtube_valida(contenido):
            return

        respuesta = messagebox.askyesno(
            "Enlace detectado",
            f"Se detectó un enlace en tu portapapeles:\n\n{contenido}\n\n¿Quieres agregarlo?"
        )
        if respuesta:
            contenido_actual = self.entry_url.get("1.0", "end").strip()
            if contenido_actual:
                self.entry_url.insert("end", "\n" + contenido)
            else:
                self.entry_url.insert("1.0", contenido)
            self.mostrar_previsualizacion()
            self.validar_entrada()

    def actualizar_yt_dlp(self, manual=False):
        if manual:
            threading.Thread(target=self._actualizar_yt_dlp_hilo, args=(True,), daemon=True).start()
        else:
            self._actualizar_yt_dlp_hilo(False)

    def _actualizar_yt_dlp_hilo(self, manual):
        if getattr(sys, "frozen", False):
            if manual:
                self.root.after(0, lambda: messagebox.showinfo(
                    "Actualización", "Esta versión empaquetada no admite actualizaciones automáticas."))
            return

        if not self.hay_conexion_internet():
            if manual:
                self.root.after(0, lambda: messagebox.showerror(
                    "Sin conexión", "No se detectó conexión a internet."))
            return

        version_anterior = ytdlp_version() or "?"

        if manual:
            self.root.after(0, lambda: self.btn_actualizar_ytdlp.config(state="disabled", text="Buscando..."))
            self.root.after(0, lambda: self.lbl_estado.config(text="Buscando actualización de yt-dlp..."))

        try:
            comando_actualizacion = (
                [sys.executable, "-m", "pip", "install", "--upgrade", "yt-dlp"]
                if os.name != "nt" else YTDLP_CMD + ["-U"]
            )
            resultado = subprocess.run(
                comando_actualizacion,
                capture_output=True, text=True, timeout=180, creationflags=_FLAGS_SIN_VENTANA
            )

            version_nueva = ytdlp_version() or version_anterior

            if resultado.returncode == 0:
                self.root.after(0, lambda v=version_nueva: self.lbl_version_ytdlp.config(text=f"yt-dlp: v{v}"))
                if version_nueva != version_anterior:
                    self.root.after(0, lambda: self.lbl_estado.config(text="yt-dlp actualizado"))
                    if manual:
                        self.root.after(0, lambda va=version_anterior, vn=version_nueva: messagebox.showinfo(
                            "Actualización completa", f"yt-dlp actualizado:\nv{va} → v{vn}"))
                elif manual:
                    self.root.after(0, lambda v=version_nueva: messagebox.showinfo(
                        "Sin novedades", f"Ya tienes la versión más reciente (v{v})."))
            elif manual:
                self.root.after(0, lambda: messagebox.showerror(
                    "Error", "No se pudo verificar o instalar la actualización."))
        except Exception as e:
            registrar_error("actualizar_yt_dlp", e)
            if manual:
                self.root.after(0, lambda: messagebox.showerror("Error", "Falló la búsqueda de actualización."))
        finally:
            if manual:
                self.root.after(0, lambda: self.btn_actualizar_ytdlp.config(state="normal", text="🔄 Buscar actualización"))

    def hay_conexion_internet(self):
        """Abre un socket TCP a un servidor DNS público en vez de descargar
        una página completa. Con internet lento (20-35 KB/s), la descarga de
        youtube.com con solo 4s de timeout daba falsos negativos; esta
        comprobación no transfiere datos, así que es rápida sin importar el
        ancho de banda disponible."""
        objetivos = [("8.8.8.8", 53), ("1.1.1.1", 53), ("208.67.222.222", 53)]
        for host, puerto in objetivos:
            try:
                socket.create_connection((host, puerto), timeout=6)
                return True
            except Exception:
                continue
        return False

    def elegir_carpeta(self):
        carpeta = filedialog.askdirectory(initialdir=self.carpeta_destino, title="Elige la carpeta de destino")
        if carpeta:
            self.carpeta_destino = carpeta
            if hasattr(self, "lbl_carpeta"):
                self.lbl_carpeta.config(text=self.carpeta_destino)
            self.ruta_org_carpeta.set(carpeta)
            self._guardar_configuracion()

    def es_url_youtube_valida(self, texto):
        patron = r'^(https?://)?(www\.|music\.)?(youtube\.com/(watch\?v=|playlist\?list=|shorts/)|youtu\.be/)[\w\-?&=]+$'
        return re.match(patron, texto.strip()) is not None

    def validar_entrada(self, evento=None):
        urls = self.obtener_lista_urls()
        if not hasattr(self, "btn_agregar_cola"):
            return
        if not urls:
            self.btn_agregar_cola.config(state="disabled")
            return
        todas_validas = all(self.es_url_youtube_valida(u) for u in urls)
        self.btn_agregar_cola.config(state="normal" if todas_validas else "disabled")

    ALTURA_MAX_ENTRY_URL = 4

    def _al_teclear_url(self, evento=None):
        self.validar_entrada(evento)
        self._ajustar_altura_entry_url()
        urls = self.obtener_lista_urls()
        if hasattr(self, "lbl_contador_urls"):
            texto = f"{len(urls)} enlace(s) listos" if urls else "Pega uno o más enlaces (uno por línea)"
            self.lbl_contador_urls.config(text=texto)

    def _ajustar_altura_entry_url(self):
        if not hasattr(self, "entry_url"):
            return
        contenido = self.entry_url.get("1.0", "end-1c")
        num_lineas = contenido.count("\n") + 1 if contenido else 1
        nueva_altura = max(1, min(num_lineas, self.ALTURA_MAX_ENTRY_URL))
        if str(self.entry_url.cget("height")) != str(nueva_altura):
            self.entry_url.configure(height=nueva_altura)

    def _log_contextual(self, mensaje):
        if not hasattr(self, "txt_contexto_log"):
            return
        max_lineas = 40
        marca = time.strftime("%H:%M:%S")
        linea = f"[{marca}] {mensaje}\n"
        self.txt_contexto_log.config(state="normal")
        self.txt_contexto_log.insert("end", linea)
        exceso = int(self.txt_contexto_log.index("end-1c").split(".")[0]) - max_lineas
        if exceso > 0:
            self.txt_contexto_log.delete("1.0", f"{exceso + 1}.0")
        self.txt_contexto_log.see("end")
        self.txt_contexto_log.config(state="disabled")

    def obtener_lista_urls(self):
        contenido = self.entry_url.get("1.0", "end").strip()
        return [linea.strip() for linea in contenido.splitlines() if linea.strip()]

    def _refrescar_tree_cola(self):
        if not hasattr(self, "tree_cola") or not self.tree_cola.winfo_exists():
            return
        self.tree_cola.delete(*self.tree_cola.get_children())
        for i, url in enumerate(self.cola_pendiente, start=1):
            texto_url = url if len(url) <= 60 else url[:57] + "..."
            self.tree_cola.insert("", "end", iid=str(i - 1), values=(i, texto_url))

        if hasattr(self, "btn_descargar") and not hasattr(self, "_descarga_en_curso"):
            self.btn_descargar.config(state="normal" if self.cola_pendiente else "disabled")

    def _agregar_a_cola(self):
        urls = self.obtener_lista_urls()
        if not urls:
            return

        invalidas = [u for u in urls if not self.es_url_youtube_valida(u)]
        if invalidas:
            messagebox.showwarning("Enlace inválido", "Uno o más enlaces no son válidos y no se agregaron.")

        urls_validas = [u for u in urls if self.es_url_youtube_valida(u)]
        duplicados = self._urls_ya_descargadas(urls_validas)

        omitir_duplicados = False
        if duplicados:
            lista_texto = "\n".join(f"• {u}" for u in duplicados[:5])
            if len(duplicados) > 5:
                lista_texto += f"\n... y {len(duplicados) - 5} más"
            respuesta = messagebox.askyesno(
                "Enlace(s) ya descargado(s)",
                f"Detectamos {len(duplicados)} enlace(s) que ya aparecen en tu historial:\n\n{lista_texto}\n\n"
                "¿Quieres agregarlos de nuevo a la cola?"
            )
            omitir_duplicados = not respuesta

        agregados = 0
        for url in urls_validas:
            if omitir_duplicados and url.strip() in duplicados:
                continue
            if url not in self.cola_pendiente:
                self.cola_pendiente.append(url)
                agregados += 1
        if agregados:
            self._log_contextual(f"{agregados} enlace(s) agregado(s) a la cola.")

        self.entry_url.delete("1.0", "end")
        for widget in self.frm_miniaturas.winfo_children():
            widget.destroy()
        self.imagenes_miniatura = []
        self.btn_agregar_cola.config(state="disabled")

        self._refrescar_tree_cola()
        if agregados:
            self.lbl_estado.config(text=f"{agregados} enlace(s) agregado(s) a la cola")

    def _cola_indice_seleccionado(self):
        seleccion = self.tree_cola.selection()
        if not seleccion:
            return None
        return int(seleccion[0])

    def _cola_subir(self):
        idx = self._cola_indice_seleccionado()
        if idx is None or idx == 0:
            return
        self.cola_pendiente[idx - 1], self.cola_pendiente[idx] = self.cola_pendiente[idx], self.cola_pendiente[idx - 1]
        self._refrescar_tree_cola()
        self.tree_cola.selection_set(str(idx - 1))

    def _cola_bajar(self):
        idx = self._cola_indice_seleccionado()
        if idx is None or idx >= len(self.cola_pendiente) - 1:
            return
        self.cola_pendiente[idx + 1], self.cola_pendiente[idx] = self.cola_pendiente[idx], self.cola_pendiente[idx + 1]
        self._refrescar_tree_cola()
        self.tree_cola.selection_set(str(idx + 1))

    def _cola_quitar(self):
        idx = self._cola_indice_seleccionado()
        if idx is None:
            return
        self.cola_pendiente.pop(idx)
        self._refrescar_tree_cola()

    def _cola_vaciar(self):
        if not self.cola_pendiente:
            return
        respuesta = messagebox.askyesno("Confirmar", f"¿Vaciar la cola con {len(self.cola_pendiente)} enlace(s)?")
        if respuesta:
            self.cola_pendiente = []
            self._refrescar_tree_cola()

    def _urls_ya_descargadas(self, urls):
        urls_historial = {r.get("url", "").strip() for r in self.historial_completo if r.get("url", "").strip()}
        return [u for u in urls if u.strip() in urls_historial]

    def _obtener_limite_velocidad(self):
        seleccion = self.combo_velocidad.get() if hasattr(self, "combo_velocidad") else "Sin límite"
        mapa = {
            "512 KB/s": 512 * 1024,
            "1 MB/s": 1 * 1024 * 1024,
            "2 MB/s": 2 * 1024 * 1024,
            "5 MB/s": 5 * 1024 * 1024,
            "10 MB/s": 10 * 1024 * 1024,
        }
        return mapa.get(seleccion, None)

    def notificar_sistema(self, titulo, mensaje):
        try:
            notification.notify(title=titulo, message=mensaje, app_name="Centro de Medios", timeout=6)
        except Exception:
            pass

    def alternar_siempre_visible(self):
        self.siempre_visible = not self.siempre_visible
        self.root.attributes('-topmost', self.siempre_visible)
        texto = "📌 Siempre visible ✓" if self.siempre_visible else "📌 Siempre visible"
        self.btn_siempre_visible.config(text=texto)

    def alternar_modo_compacto(self):
        if not self.modo_compacto:
            self.sidebar.grid_remove()
            self.header.grid_remove()
            self.area_principal.grid_configure(padx=10, pady=10)
            self.root.minsize(500, 280)
            self.root.geometry("720x420")
            self.btn_compacto.config(text="▣ Restaurar interfaz")
            self.modo_compacto = True
        else:
            self.sidebar.grid()
            self.header.grid()
            self.area_principal.grid_configure(padx=18, pady=14)
            self.root.minsize(1000, 650)
            self.root.geometry("1240x760")
            self.btn_compacto.config(text="▣ Modo compacto")
            self.modo_compacto = False

    def registrar_historial(self, tipo, titulo, url=""):
        self._log_contextual(f"✔ Completado: {titulo} ({tipo.upper()})")
        self.historial_completo.insert(0, {
            "id": uuid.uuid4().hex,
            "tipo": tipo.upper(),
            "titulo": titulo,
            "fecha": time.strftime("%Y-%m-%d"),
            "url": url
        })
        self.historial_completo = self.historial_completo[:200]

        if hasattr(self, "var_buscar_historial") and not self.var_buscar_historial.get().strip():
            self._refrescar_tree_historial(self.historial_completo)
        elif hasattr(self, "var_buscar_historial"):
            self._filtrar_historial()

        self._guardar_historial_en_disco(tipo, titulo)
        self._actualizar_contador_descargas()

    def _cargar_historial_guardado(self):
        if os.path.exists(ARCHIVO_HISTORIAL):
            try:
                with open(ARCHIVO_HISTORIAL, "r", encoding="utf-8") as archivo:
                    registros = json.load(archivo)
                for registro in registros:
                    if "id" not in registro:
                        registro["id"] = uuid.uuid4().hex
                    if "fecha" not in registro:
                        registro["fecha"] = ""
                    if "url" not in registro:
                        registro["url"] = ""
                self.historial_completo = registros
                self._refrescar_tree_historial(self.historial_completo)
            except Exception:
                pass
        self._actualizar_contador_descargas()

    def _refrescar_tree_historial(self, registros):
        if not hasattr(self, "tree_historial") or not self.tree_historial.winfo_exists():
            return
        self.tree_historial.delete(*self.tree_historial.get_children())
        for registro in registros:
            tipo = registro.get("tipo", "").upper()
            icono = "🎬" if tipo == "VIDEO" else "🎵" if tipo == "AUDIO" else "📄"
            self.tree_historial.insert("", "end", iid=registro["id"],
                                        values=(f"{icono} {tipo}", registro.get("titulo", "")))

    def _filtrar_historial(self):
        texto = self.var_buscar_historial.get().strip().lower()
        if not texto:
            self._refrescar_tree_historial(self.historial_completo)
            return
        filtrados = [r for r in self.historial_completo if texto in r.get("titulo", "").lower()]
        self._refrescar_tree_historial(filtrados)

    def _limpiar_busqueda_historial(self):
        self.var_buscar_historial.set("")

    def _obtener_entrada_historial_seleccionada(self):
        seleccion = self.tree_historial.selection()
        if not seleccion:
            return None
        iid = seleccion[0]
        return next((r for r in self.historial_completo if r.get("id") == iid), None)

    def _buscar_archivo_historial(self, titulo):
        nombre_limpio = "".join(c for c in titulo if c.isalnum() or c in " -_").strip()
        if not nombre_limpio or not os.path.isdir(self.carpeta_destino):
            return None
        coincidencias = glob.glob(os.path.join(self.carpeta_destino, nombre_limpio + ".*"))
        coincidencias += glob.glob(os.path.join(self.carpeta_destino, nombre_limpio + " (*).*"))
        return coincidencias[0] if coincidencias else None

    def _abrir_desde_historial(self, evento):
        entrada = self._obtener_entrada_historial_seleccionada()
        if not entrada:
            return
        self._menu_abrir_archivo(entrada)

    def _mostrar_menu_historial(self, evento):
        iid = self.tree_historial.identify_row(evento.y)
        if not iid:
            return
        self.tree_historial.selection_set(iid)
        self.menu_historial.tk_popup(evento.x_root, evento.y_root)

    def _menu_abrir_archivo(self, entrada=None):
        entrada = entrada or self._obtener_entrada_historial_seleccionada()
        if not entrada:
            return
        titulo = entrada.get("titulo", "")
        ruta_archivo = self._buscar_archivo_historial(titulo)

        if ruta_archivo:
            try:
                abrir_con_aplicacion_sistema(ruta_archivo)
            except Exception as e:
                registrar_error("abrir_archivo_historial", e)
                messagebox.showerror("Error", "No se pudo abrir el archivo.")
        else:
            respuesta = messagebox.askyesno(
                "Archivo no encontrado",
                f'No se encontró "{titulo}" en la carpeta actual.\n\n¿Quieres abrir la carpeta de destino de todas formas?'
            )
            if respuesta:
                self._menu_abrir_carpeta(entrada)

    def _menu_abrir_carpeta(self, entrada=None):
        entrada = entrada or self._obtener_entrada_historial_seleccionada()
        if not entrada:
            return
        if not os.path.isdir(self.carpeta_destino):
            messagebox.showwarning("No encontrado", "La carpeta de destino no existe.")
            return
        try:
            abrir_con_aplicacion_sistema(self.carpeta_destino)
        except Exception as e:
            registrar_error("abrir_carpeta_historial", e)
            messagebox.showerror("Error", "No se pudo abrir la carpeta.")

    def _menu_eliminar_registro(self, entrada=None):
        entrada = entrada or self._obtener_entrada_historial_seleccionada()
        if not entrada:
            return
        respuesta = messagebox.askyesno(
            "Confirmar",
            f'¿Eliminar "{entrada.get("titulo", "")}" del historial?\n\nEsto NO elimina el archivo del disco.'
        )
        if not respuesta:
            return
        self.historial_completo = [r for r in self.historial_completo if r.get("id") != entrada.get("id")]
        self._filtrar_historial() if getattr(self, "var_buscar_historial", None) and self.var_buscar_historial.get().strip() else self._refrescar_tree_historial(self.historial_completo)
        self._sincronizar_historial_en_disco()

    def _menu_eliminar_archivo_disco(self, entrada=None):
        entrada = entrada or self._obtener_entrada_historial_seleccionada()
        if not entrada:
            return
        titulo = entrada.get("titulo", "")
        ruta_archivo = self._buscar_archivo_historial(titulo)

        if not ruta_archivo:
            messagebox.showwarning("No encontrado", f'No se encontró el archivo de "{titulo}" en la carpeta actual.')
            return

        respuesta = messagebox.askyesno(
            "Eliminar archivo",
            f'¿Eliminar PERMANENTEMENTE el archivo?\n\n{os.path.basename(ruta_archivo)}\n\nEsta acción no se puede deshacer.'
        )
        if not respuesta:
            return

        try:
            os.remove(ruta_archivo)
        except Exception as e:
            registrar_error("eliminar_archivo_historial", e)
            messagebox.showerror("Error", "No se pudo eliminar el archivo.")
            return

        self.historial_completo = [r for r in self.historial_completo if r.get("id") != entrada.get("id")]
        self._filtrar_historial() if getattr(self, "var_buscar_historial", None) and self.var_buscar_historial.get().strip() else self._refrescar_tree_historial(self.historial_completo)
        self._sincronizar_historial_en_disco()
        self.lbl_estado.config(text="Archivo eliminado")

    def _sincronizar_historial_en_disco(self):
        try:
            with open(ARCHIVO_HISTORIAL, "w", encoding="utf-8") as archivo:
                json.dump(self.historial_completo, archivo, ensure_ascii=False, indent=2)
        except Exception as e:
            registrar_error("sincronizar_historial", e)

    def _actualizar_contador_descargas(self):
        if not hasattr(self, "lbl_contador_header"):
            return
        hoy = time.strftime("%Y-%m-%d")
        videos = sum(1 for r in self.historial_completo if r.get("tipo") == "VIDEO" and r.get("fecha") == hoy)
        audios = sum(1 for r in self.historial_completo if r.get("tipo") == "AUDIO" and r.get("fecha") == hoy)
        self.lbl_contador_header.config(text=f"📊 {videos} videos • {audios} audios descargados hoy")
        self._actualizar_estadisticas_rapidas()

    def _actualizar_estadisticas_rapidas(self):
        if not hasattr(self, "lbl_stat_total"):
            return
        total = len(self.historial_completo)
        videos = sum(1 for r in self.historial_completo if r.get("tipo") == "VIDEO")
        audios = sum(1 for r in self.historial_completo if r.get("tipo") == "AUDIO")
        self.lbl_stat_total.config(text=f"📥 {total} descargas totales")
        self.lbl_stat_desglose.config(text=f"🎬 {videos} videos  •  🎵 {audios} audios")
        threading.Thread(target=self._calcular_espacio_usado, daemon=True).start()

    def _calcular_espacio_usado(self):
        try:
            total_bytes = 0
            if os.path.isdir(self.carpeta_destino):
                for nombre in os.listdir(self.carpeta_destino):
                    ruta = os.path.join(self.carpeta_destino, nombre)
                    try:
                        if os.path.isfile(ruta):
                            total_bytes += os.path.getsize(ruta)
                    except Exception:
                        continue
            texto = self._formatear_tamano(total_bytes) if total_bytes else "Carpeta vacía"
            self.root.after(0, lambda t=texto: self.lbl_stat_espacio.config(text=f"💾 {t} usados en la carpeta de destino"))
        except Exception:
            self.root.after(0, lambda: self.lbl_stat_espacio.config(text="💾 Espacio usado: N/D"))

    def _actualizar_titulo_cola(self, titulo):
        if hasattr(self, "_cola_indice") and hasattr(self, "_cola_total"):
            self.lbl_cola.config(text=f"📦 Elemento {self._cola_indice} de {self._cola_total}: {titulo}")

    def _limpiar_historial_completo(self):
        if not self.historial_completo:
            messagebox.showinfo("Historial vacío", "No hay registros para eliminar.")
            return

        respuesta = messagebox.askyesno(
            "Confirmar",
            f"¿Seguro que quieres eliminar los {len(self.historial_completo)} registros del historial?\n\n"
            "Esto NO elimina los archivos descargados, solo el registro."
        )
        if not respuesta:
            return

        self.historial_completo = []
        self._refrescar_tree_historial(self.historial_completo)

        if hasattr(self, "var_buscar_historial"):
            self.var_buscar_historial.set("")

        try:
            if os.path.exists(ARCHIVO_HISTORIAL):
                os.remove(ARCHIVO_HISTORIAL)
        except Exception as e:
            registrar_error("limpiar_historial", e)

        self.lbl_estado.config(text="Historial eliminado")

    def _guardar_historial_en_disco(self, tipo, titulo):
        self._sincronizar_historial_en_disco()

    def _formatear_duracion(self, segundos):
        if not segundos: return "Duración desconocida"
        segundos = int(segundos)
        horas, resto = divmod(segundos, 3600)
        minutos, seg = divmod(resto, 60)
        return f"{horas}:{minutos:02d}:{seg:02d}" if horas > 0 else f"{minutos}:{seg:02d}"

    def _formatear_tamano(self, bytes_aprox):
        if not bytes_aprox: return "Tamaño estimado: N/D"
        mb = bytes_aprox / (1024 * 1024)
        return f"~{mb/1024:.1f} GB" if mb >= 1024 else f"~{mb:.0f} MB"

    def mostrar_previsualizacion(self):
        urls = self.obtener_lista_urls()
        for widget in self.frm_miniaturas.winfo_children():
            widget.destroy()
        self.imagenes_miniatura = []
        if not urls: return
        for url in urls[:5]:
            lbl = ttk.Label(self.frm_miniaturas, text="Cargando...", style="Card.TLabel")
            lbl.pack(side="left", padx=4)
            threading.Thread(target=self._cargar_miniatura, args=(url, lbl), daemon=True).start()
        if len(urls) > 5:
            ttk.Label(self.frm_miniaturas, text=f"+{len(urls) - 5} más", style="Card.TLabel").pack(side="left", padx=4)

    def _cargar_miniatura(self, url, lbl):
        try:
            info = ytdlp_extraer_info(url, args_extra=["--flat-playlist", "--playlist-items", "1"], timeout=60)

            if info.get('_type') == 'playlist':
                entradas = [e for e in (info.get('entries') or []) if e]
                primera = entradas[0] if entradas else {}
                miniatura_url = (info.get('thumbnail')
                                 or ((info.get('thumbnails') or [{}])[-1].get('url'))
                                 or ((primera.get('thumbnails') or [{}])[-1].get('url')))
                total = info.get('playlist_count') or len(entradas)
                nombre = (info.get('title') or "Playlist")[:28]
                texto_info = f"📀 {nombre}\nPlaylist" + (f" • {total} videos" if total else "")
            else:
                miniatura_url = info.get('thumbnail')
                duracion = self._formatear_duracion(info.get('duration'))
                canal = info.get('uploader') or info.get('channel') or "Canal desconocido"
                tamano = self._formatear_tamano(info.get('filesize_approx') or info.get('filesize'))
                texto_info = f"{canal}\n{duracion} • {tamano}"

            if not miniatura_url:
                self.root.after(0, lambda: self._actualizar_lbl_seguro(lbl, text=f"Sin miniatura\n{texto_info}"))
                return

            with urllib.request.urlopen(miniatura_url, timeout=10) as respuesta:
                datos_imagen = respuesta.read()

            imagen = Image.open(io.BytesIO(datos_imagen))
            imagen.thumbnail((120, 68))
            self.root.after(0, lambda: self._mostrar_imagen(imagen, lbl, texto_info))
        except Exception:
            self.root.after(0, lambda: self._actualizar_lbl_seguro(lbl, text="Error al cargar"))

    def _actualizar_lbl_seguro(self, lbl, **kwargs):
        try:
            if lbl.winfo_exists():
                lbl.config(**kwargs)
        except tk.TclError:
            pass

    def _mostrar_imagen(self, imagen_pil, lbl, texto_info):
        try:
            if not lbl.winfo_exists():
                return
            foto = ImageTk.PhotoImage(imagen_pil)
            self.imagenes_miniatura.append(foto)
            lbl.config(image=foto, text=texto_info, compound="top", justify="center", font=("Segoe UI", 7))
        except tk.TclError:
            pass

    def _convertir_audio_pyav(self, ruta_entrada, ruta_salida, formato, bitrate_kbps):
        mapa_codecs = {"mp3": "libmp3lame", "wav": "pcm_s16le", "ogg": "libvorbis"}
        codec_salida = mapa_codecs.get(formato, "libmp3lame")

        entrada = av.open(ruta_entrada)
        salida = av.open(ruta_salida, mode="w")

        stream_in = entrada.streams.audio[0]
        stream_out = salida.add_stream(codec_salida, rate=stream_in.codec_context.sample_rate)
        if formato != "wav":
            stream_out.bit_rate = bitrate_kbps * 1000

        for paquete in entrada.demux(stream_in):
            for frame in paquete.decode():
                for paquete_out in stream_out.encode(frame):
                    salida.mux(paquete_out)

        for paquete_out in stream_out.encode(None):
            salida.mux(paquete_out)

        entrada.close()
        salida.close()

    def _vtt_a_srt(self, ruta_vtt, ruta_srt):
        with open(ruta_vtt, "r", encoding="utf-8") as archivo:
            contenido = archivo.read()

        bloques = re.split(r'\n\n+', contenido.strip())
        salida = []
        contador = 1
        for bloque in bloques:
            lineas = bloque.strip().splitlines()
            lineas = [l for l in lineas if not l.upper().startswith("WEBVTT") and not l.startswith("Kind:") and not l.startswith("Language:")]
            if not lineas: continue
            linea_tiempo = next((l for l in lineas if "-->" in l), None)
            if not linea_tiempo: continue
            linea_tiempo = linea_tiempo.replace(".", ",").split(" ")[0] + " --> " + linea_tiempo.replace(".", ",").split("-->")[1].strip().split(" ")[0]
            texto = [l for l in lineas if "-->" not in l]
            if not texto: continue
            salida.append(f"{contador}\n{linea_tiempo}\n" + "\n".join(texto))
            contador += 1

        with open(ruta_srt, "w", encoding="utf-8") as archivo:
            archivo.write("\n\n".join(salida))

    def fusionar_streams(self, ruta_video, ruta_audio, ruta_salida):
        ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

        comando = [
            ffmpeg_bin, "-y",
            "-i", ruta_video,
            "-i", ruta_audio,
            "-c:v", "copy",
            "-c:a", "copy",
            "-map", "0:v:0",
            "-map", "1:a:0",
            ruta_salida
        ]

        resultado = subprocess.run(comando, capture_output=True, text=True, creationflags=flags)
        if resultado.returncode != 0:
            raise Exception(f"ffmpeg falló al fusionar: {resultado.stderr[-500:]}")

    def hook_progreso(self, d):
        if self.cancelar_descarga.is_set():
            raise Exception("CANCELADO_POR_USUARIO")
        if d['status'] == 'downloading':
            try:
                pct_limpio = d.get('_pct_directo', 0.0)
                velocidad = d.get('_velocidad_str') or "---"
                eta = d.get('_eta_str') or "--:--"

                self.root.after(0, lambda: self.actualizar_ui_progreso(pct_limpio, f"Descargando: {velocidad} • {eta} restantes"))
            except Exception:
                pass
        elif d['status'] == 'finished':
            self.root.after(0, lambda: self.lbl_estado.config(text="Procesando archivo..."))

    def actualizar_ui_progreso(self, pct, texto):
        self.barra["value"] = pct
        self.lbl_estado.config(text=texto)
        if hasattr(self, "progress_contexto"):
            self.progress_contexto["value"] = pct
        if hasattr(self, "progress_quick"):
            self.progress_quick["value"] = pct
        if hasattr(self, "lbl_contexto_tarea"):
            self.lbl_contexto_tarea.config(text=texto)
        if hasattr(self, "lbl_quick_tarea"):
            self.lbl_quick_tarea.config(text=texto)

    def iniciar_descarga(self):
        if not self.cola_pendiente:
            messagebox.showwarning("Atención", "Agrega al menos un enlace a la cola antes de descargar.")
            return

        if self.recortar_clip.get():
            _, _, error = self._validar_rango_recorte()
            if error:
                messagebox.showerror("Rango inválido", error)
                return

        self._descarga_en_curso = True
        self.btn_descargar.config(state="disabled", text="Verificando conexión...")
        self.btn_agregar_cola.config(state="disabled")
        urls = list(self.cola_pendiente)
        self._log_contextual(f"Iniciando descarga de {len(urls)} elemento(s)...")
        threading.Thread(target=self._verificar_conexion_y_arrancar, args=(urls,), daemon=True).start()

    def _verificar_conexion_y_arrancar(self, urls):
        if not self.hay_conexion_internet():
            self.root.after(0, self._descarga_sin_conexion)
            return

        self.cancelar_descarga.clear()
        self.root.after(0, lambda: self.btn_descargar.config(text="Verificando enlaces..."))
        self.root.after(0, lambda: self.btn_cancelar.config(state="normal"))
        self.root.after(0, lambda: self.btn_pausar.config(state="normal", text="⏸ Pausar"))
        self.verificar_y_procesar(urls)

    def verificar_y_procesar(self, urls):
        urls_finales = []
        self._info_cache = {}
        for url in urls:
            if self.cancelar_descarga.is_set():
                break
            self.root.after(0, lambda: self.lbl_estado.config(text="Analizando enlace / playlist (puede tardar)..."))
            es_pl, info = self.es_playlist(url)

            if es_pl is None:
                if "list=" in url and "watch?v=" not in url:
                    self.root.after(0, lambda u=url: self._log_contextual(f"No se pudo analizar la playlist: {u}"))
                    self.root.after(0, lambda: messagebox.showwarning(
                        "Playlist", "No se pudo leer la playlist (timeout o error de red). Intenta de nuevo."))
                else:
                    urls_finales.append(url)
                continue

            if es_pl:
                entradas = [e for e in (info.get('entries') or []) if e]
                titulo_pl = info.get('title', 'Playlist')

                def _url_de(e):
                    u = e.get('url') or e.get('webpage_url')
                    if u and u.startswith("http"):
                        return u
                    if e.get('id'):
                        return f"https://www.youtube.com/watch?v={e['id']}"
                    return None

                lista_urls = []
                for e in entradas:
                    u = _url_de(e)
                    if not u:
                        continue
                    lista_urls.append(u)
                    datos = dict(e)
                    if not datos.get('thumbnail'):
                        thumbs = datos.get('thumbnails') or []
                        if thumbs and thumbs[-1].get('url'):
                            datos['thumbnail'] = thumbs[-1]['url']
                    if not datos.get('uploader'):
                        datos['uploader'] = datos.get('channel') or datos.get('artist')
                    if datos.get('title'):
                        self._info_cache[u] = datos

                if not lista_urls:
                    continue

                decision = self._preguntar_playlist(titulo_pl, len(lista_urls))
                if decision == "todo":
                    urls_finales.extend(lista_urls)
                elif decision == "uno":
                    urls_finales.append(lista_urls[0])
            else:
                self._info_cache[url] = info
                urls_finales.append(url)

        if not urls_finales:
            self.root.after(0, self.cola_cancelada)
            return

        self.root.after(0, lambda: self.barra.config(value=0))
        self.root.after(0, lambda: self.btn_descargar.config(text="Descargando..."))
        self.procesar_cola(urls_finales)

    def _preguntar_playlist(self, titulo, cantidad):
        resultado = {"valor": "cancelar"}
        evento = threading.Event()

        def mostrar_dialogo():
            ventana = tk.Toplevel(self.root)
            ventana.title("Playlist detectada")
            ventana.geometry("380x160")
            ventana.grab_set()

            ttk.Label(ventana, text=f'Se detectó la playlist:\n"{titulo}" ({cantidad} videos)', font=("Segoe UI", 10), justify="center").pack(pady=(20, 14))

            frm_btns = ttk.Frame(ventana)
            frm_btns.pack()

            def elegir(valor):
                resultado["valor"] = valor
                try:
                    ventana.destroy()
                except Exception:
                    pass
                evento.set()

            # Si cierran con la X, también se libera el hilo (antes se colgaba)
            ventana.protocol("WM_DELETE_WINDOW", lambda: elegir("cancelar"))

            ttk.Button(frm_btns, text="Descargar todo", bootstyle="primary", command=lambda: elegir("todo")).pack(side="left", padx=6)
            ttk.Button(frm_btns, text="Solo este video", bootstyle="secondary", command=lambda: elegir("uno")).pack(side="left", padx=6)
            ttk.Button(frm_btns, text="Cancelar", bootstyle="danger-outline", command=lambda: elegir("cancelar")).pack(side="left", padx=6)

        self.root.after(0, mostrar_dialogo)
        evento.wait()
        return resultado["valor"]

    def _descarga_sin_conexion(self):
        if hasattr(self, "_descarga_en_curso"):
            del self._descarga_en_curso
        self.btn_descargar.config(state="normal", text="⬇ Descargar")
        self.btn_cancelar.config(state="disabled")
        self.btn_agregar_cola.config(state="normal" if self.cola_pendiente else "disabled")
        self.lbl_estado.config(text="Sin conexión")
        messagebox.showerror("Sin conexión", "No se detectó conexión a internet.")

    def procesar_cola(self, urls):
        total = len(urls)
        self.root.after(0, lambda t=total: self.barra_cola.config(maximum=t, value=0))

        for indice, url in enumerate(urls, start=1):
            if self.cancelar_descarga.is_set(): break

            self._cola_indice = indice
            self._cola_total = total
            self.root.after(0, lambda i=indice, t=total: self.lbl_cola.config(text=f"📦 Elemento {i} de {t}"))
            self.root.after(0, lambda i=indice, t=total: self.lbl_estado.config(text=f"Descargando video {i} de {t}..."))
            self.root.after(0, lambda: self.barra.config(value=0))

            exito = False
            for intento in range(1, 4):
                if self.cancelar_descarga.is_set(): break
                try:
                    self.proceso_descarga(url)
                    exito = True
                    break
                except Exception as e:
                    if "CANCELADO_POR_USUARIO" in str(e): break
                    registrar_error("procesar_cola", e)
                    self.root.after(0, lambda m=str(e)[-300:]: self._log_contextual(f"Error: {m}"))
                    if not self.hay_conexion_internet():
                        self.root.after(0, lambda i=intento: self.lbl_estado.config(text=f"Sin conexión, reintentando ({i}/3)..."))
                        time.sleep(4)
                        continue
                    else:
                        self.root.after(0, lambda: self.notificar_sistema("Error", "Falló un enlace de la cola."))
                        break

            if not exito and not self.cancelar_descarga.is_set():
                self.root.after(0, lambda u=url: self.notificar_sistema("Fallo", f"Sin respuesta para:\n{u}"))

            self.root.after(0, lambda i=indice: self.barra_cola.config(value=i))

        if self.cancelar_descarga.is_set():
            self.root.after(0, self.cola_cancelada)
        else:
            self.root.after(0, self.cola_finalizada)

    def cola_cancelada(self):
        self.barra["value"] = 0
        self.lbl_cola.config(text="")
        if hasattr(self, "_descarga_en_curso"):
            del self._descarga_en_curso
        self.btn_descargar.config(state="normal", text="⬇ Descargar")
        self.btn_cancelar.config(state="disabled")
        self.btn_pausar.config(state="disabled", text="⏸ Pausar")
        self.pausar_descarga.clear()
        self._proceso_pid_actual = None
        self.btn_agregar_cola.config(state="disabled")
        self.lbl_estado.config(text="Descarga cancelada")

    def cola_finalizada(self):
        self.barra["value"] = 100
        self.lbl_cola.config(text="✅ Cola completada")
        if hasattr(self, "_descarga_en_curso"):
            del self._descarga_en_curso
        self.cola_pendiente = []
        self._refrescar_tree_cola()
        self.btn_descargar.config(state="normal", text="⬇ Descargar")
        self.btn_cancelar.config(state="disabled")
        self.btn_pausar.config(state="disabled", text="⏸ Pausar")
        self.pausar_descarga.clear()
        self._proceso_pid_actual = None
        self.btn_agregar_cola.config(state="disabled")
        self.lbl_estado.config(text=f"¡Cola completa! Guardado en: {self.carpeta_destino}")
        self.entry_url.delete("1.0", "end")

        self.notificar_sistema("Descarga completa", "Proceso finalizado con éxito.")
        if messagebox.askyesno("Éxito", "¿Abrir la carpeta de destino?"):
            try:
                abrir_con_aplicacion_sistema(self.carpeta_destino)
            except Exception as e:
                registrar_error("abrir_carpeta", e)

    def _obtener_info_seguro(self, url):
        """Usa la info que ya se obtuvo al analizar la playlist (sin red).
        Si no existe, consulta con timeout corto y, si falla, sigue con info mínima."""
        cache = getattr(self, "_info_cache", {})
        if url in cache:
            self.root.after(0, lambda: self._log_contextual("Usando información ya obtenida de la lista."))
            return cache[url]

        self.root.after(0, lambda: self.lbl_estado.config(text="Obteniendo información del video..."))
        try:
            return ytdlp_extraer_info(url, args_extra=["--no-playlist"], timeout=30)
        except Exception as e:
            registrar_error("obtener_info", e)
            self.root.after(0, lambda m=str(e)[-200:]: self._log_contextual(f"Info limitada, se continúa: {m}"))
            m = re.search(r'[?&]v=([\w\-]{6,})', url)
            return {"title": f"video_{m.group(1)}" if m else f"video_{int(time.time())}"}

    def _ruta_sin_colision(self, ruta):
        if not os.path.exists(ruta): return ruta
        base, ext = os.path.splitext(ruta)
        contador = 1
        while os.path.exists(f"{base} ({contador}){ext}"): contador += 1
        return f"{base} ({contador}){ext}"

    def proceso_descarga(self, url):
        os.makedirs(self.carpeta_destino, exist_ok=True)
        modo = self.tipo_descarga.get()
        seleccion_calidad = self.combo_calidad.get()

        if modo == "audio":
            bitrate = "320" if "320" in seleccion_calidad else ("128" if "128" in seleccion_calidad else "192")
            formato_audio = self.combo_formato.get().lower()
            id_temp = f"{int(time.time() * 1000)}_{threading.get_ident()}"

            outtmpl_audio = os.path.join(self.carpeta_destino, f'temp_audio_{id_temp}.%(ext)s')

            try:
                info = self._obtener_info_seguro(url)
                self.ultimo_titulo = info.get('title', 'Archivo descargado')
                self.root.after(0, lambda t=self.ultimo_titulo: self._actualizar_titulo_cola(t))

                ytdlp_descargar(
                    url, formato='bestaudio/best', outtmpl=outtmpl_audio,
                    hook_progreso=self.hook_progreso, cancelar_evento=self.cancelar_descarga,
                    ffmpeg_location=imageio_ffmpeg.get_ffmpeg_exe(),
                    ratelimit=self._obtener_limite_velocidad(),
                    on_pid=lambda pid: setattr(self, "_proceso_pid_actual", pid),
                )

                ruta_audio_raw = glob.glob(os.path.join(self.carpeta_destino, f'temp_audio_{id_temp}.*'))[0]
                self.root.after(0, lambda: self.lbl_estado.config(text="Convirtiendo audio..."))
                nombre_limpio = "".join(c for c in self.ultimo_titulo if c.isalnum() or c in " -_").strip()
                ruta_salida = self._ruta_sin_colision(os.path.join(self.carpeta_destino, f"{nombre_limpio}.{formato_audio}"))
                
                self._convertir_audio_pyav(ruta_audio_raw, ruta_salida, formato_audio, int(bitrate))
                os.remove(ruta_audio_raw)

                self.root.after(0, lambda: self.lbl_estado.config(text="Guardando metadatos..."))
                self._escribir_metadatos_basicos(ruta_salida, info, formato_audio)

                if self.recortar_clip.get():
                    inicio_seg, fin_seg, error = self._validar_rango_recorte()
                    if not error:
                        self.root.after(0, lambda: self.lbl_estado.config(text="Recortando clip..."))
                        self._recortar_clip_ffmpeg(ruta_salida, inicio_seg, fin_seg)

                if self.incluir_caratula.get():
                    self.root.after(0, lambda: self.lbl_estado.config(text="Guardando carátula..."))
                    datos_imagen = self._descargar_bytes_miniatura(info)
                    if datos_imagen:
                        datos_imagen = self._recortar_imagen_cuadrada(datos_imagen)
                        if formato_audio == "mp3":
                            self._embeber_caratula_mp3(ruta_salida, datos_imagen)
                        else:
                            base_sin_ext = os.path.splitext(ruta_salida)[0]
                            self._guardar_caratula_externa(base_sin_ext, datos_imagen)

                if self.incluir_letras.get():
                    self.root.after(0, lambda: self.lbl_estado.config(text="Buscando letras..."))
                    self._descargar_letras(self.ultimo_titulo)

                self.root.after(0, lambda u=url: self.descarga_exitosa(u))
            except Exception as e:
                detalle = traceback.format_exc()
                self.root.after(0, lambda d=detalle: self.descarga_error(d))
                raise
            return
        else:
            es_automatica = "Automatica" in seleccion_calidad or "Mejor Disponible" in seleccion_calidad
            altura = None if es_automatica else (
                2160 if "4K" in seleccion_calidad else (
                1440 if "2K" in seleccion_calidad else (
                1080 if "1080p" in seleccion_calidad else (
                720 if "720p" in seleccion_calidad else None)))
            )
            id_temp = f"{int(time.time() * 1000)}_{threading.get_ident()}"

            try:
                self.root.after(0, lambda: self.lbl_estado.config(text="Descargando video..."))
                extension_salida = self.combo_formato.get().lower()
                filtro_altura = f"[height<={altura}]" if altura else ""

                if extension_salida == "mp4":
                    formato_video_str = (f'bestvideo{filtro_altura}[vcodec^=avc1]/bestvideo{filtro_altura}[ext=mp4]/'
                                         f'bestvideo{filtro_altura}/best{filtro_altura}[ext=mp4]/'
                                         f'best{filtro_altura}/best[ext=mp4]/best')
                    formato_audio_str = 'bestaudio[ext=m4a]/bestaudio'

                else:
                    formato_video_str = (f'bestvideo{filtro_altura}[vcodec!*=av01]/bestvideo{filtro_altura}/'
                                         f'best{filtro_altura}/best')
                    formato_audio_str = 'bestaudio'

                info = self._obtener_info_seguro(url)
                self.ultimo_titulo = info.get('title', 'Archivo descargado')
                self.root.after(0, lambda t=self.ultimo_titulo: self._actualizar_titulo_cola(t))

                ytdlp_descargar(
                    url, formato=formato_video_str,
                    outtmpl=os.path.join(self.carpeta_destino, f'temp_video_{id_temp}.%(ext)s'),
                    hook_progreso=self.hook_progreso, cancelar_evento=self.cancelar_descarga,
                    ffmpeg_location=imageio_ffmpeg.get_ffmpeg_exe(),
                    ratelimit=self._obtener_limite_velocidad(),
                    on_pid=lambda pid: setattr(self, "_proceso_pid_actual", pid),
                )
                ruta_video = glob.glob(os.path.join(self.carpeta_destino, f'temp_video_{id_temp}.*'))[0]

                if self.incluir_subtitulos.get():
                    self.root.after(0, lambda: self.lbl_estado.config(text="Descargando subtítulos..."))
                    nombre_limpio_sub = "".join(c for c in self.ultimo_titulo if c.isalnum() or c in " -_").strip()
                    idiomas_sub = [x.strip() for x in self.idioma_subtitulos.split(',') if x.strip()] or ['es']
                    try:
                        subprocess.run(
                            [
                                *YTDLP_CMD, "--no-warnings", "--skip-download",
                                "--write-subs", "--write-auto-subs",
                                "--sub-langs", ",".join(idiomas_sub), "--sub-format", "vtt",
                                "-o", os.path.join(self.carpeta_destino, f'{nombre_limpio_sub}.%(ext)s'),
                                url,
                            ],
                            capture_output=True, text=True, timeout=60, creationflags=_FLAGS_SIN_VENTANA
                        )
                        for ruta_vtt in glob.glob(os.path.join(self.carpeta_destino, f'{nombre_limpio_sub}*.vtt')):
                            ruta_srt = ruta_vtt.rsplit(".", 1)[0] + ".srt"
                            self._vtt_a_srt(ruta_vtt, ruta_srt)
                            os.remove(ruta_vtt)
                    except Exception: pass

                self.root.after(0, lambda: self.lbl_estado.config(text="Descargando audio..."))
                ytdlp_descargar(
                    url, formato=formato_audio_str,
                    outtmpl=os.path.join(self.carpeta_destino, f'temp_audio_{id_temp}.%(ext)s'),
                    hook_progreso=self.hook_progreso, cancelar_evento=self.cancelar_descarga,
                    ffmpeg_location=imageio_ffmpeg.get_ffmpeg_exe(),
                    ratelimit=self._obtener_limite_velocidad(),
                    on_pid=lambda pid: setattr(self, "_proceso_pid_actual", pid),
                )
                ruta_audio = glob.glob(os.path.join(self.carpeta_destino, f'temp_audio_{id_temp}.*'))[0]

                self.root.after(0, lambda: self.lbl_estado.config(text="Fusionando video y audio..."))
                nombre_limpio = "".join(c for c in self.ultimo_titulo if c.isalnum() or c in " -_").strip()
                ruta_salida = self._ruta_sin_colision(os.path.join(self.carpeta_destino, f"{nombre_limpio}.{extension_salida}"))
                
                self.fusionar_streams(ruta_video, ruta_audio, ruta_salida)
                os.remove(ruta_video)
                os.remove(ruta_audio)

                self.root.after(0, lambda: self.lbl_estado.config(text="Guardando metadatos..."))
                self._escribir_metadatos_video(ruta_salida, info, extension_salida)

                if self.recortar_clip.get():
                    inicio_seg, fin_seg, error = self._validar_rango_recorte()
                    if not error:
                        self.root.after(0, lambda: self.lbl_estado.config(text="Recortando clip..."))
                        self._recortar_clip_ffmpeg(ruta_salida, inicio_seg, fin_seg)

                if self.incluir_caratula.get():
                    self.root.after(0, lambda: self.lbl_estado.config(text="Incrustando miniatura..."))
                    datos_imagen = self._descargar_bytes_miniatura(info)
                    if datos_imagen:
                        datos_imagen = self._a_jpeg(datos_imagen)
                        if self._embeber_caratula_video(ruta_salida, datos_imagen, extension_salida):
                            # Reponer la fecha de creación (el remux de MKV la reinicia)
                            self._establecer_fecha_creacion_archivo(
                                ruta_salida, info.get('upload_date') or info.get('release_date'))
                        else:
                            # WEBM u otro fallo: se deja como archivo .jpg al lado
                            base_sin_ext = os.path.splitext(ruta_salida)[0]
                            self._guardar_caratula_externa(base_sin_ext, datos_imagen)

                self.root.after(0, lambda u=url: self.descarga_exitosa(u))
            except Exception as e:
                detalle = traceback.format_exc()
                self.root.after(0, lambda d=detalle: self.descarga_error(d))
                raise
            return

    def _limpiar_titulo_busqueda(self, titulo):
        texto = re.sub(r'\([^)]*\)|\[[^\]]*\]', '', titulo)
        palabras_ruido = ['official video', 'official music video', 'official audio', 'lyrics', 'lyric video', 'audio oficial', 'video oficial', 'hd', '4k', 'remastered', 'visualizer']
        for palabra in palabras_ruido:
            texto = re.sub(re.escape(palabra), '', texto, flags=re.IGNORECASE)
        texto = re.sub(r'\bfeat\.?\b', 'ft', texto, flags=re.IGNORECASE)
        return re.sub(r'\s+', ' ', re.sub(r'[|_]+', ' ', texto)).strip(" -")

    def _descargar_letras(self, titulo):
        try:
            titulo_busqueda = self._limpiar_titulo_busqueda(titulo)
            letras = syncedlyrics.search(titulo_busqueda) or syncedlyrics.search(titulo)
            if letras:
                nombre_limpio = "".join(c for c in titulo if c.isalnum() or c in " -_").strip()
                with open(os.path.join(self.carpeta_destino, f"{nombre_limpio}.lrc"), "w", encoding="utf-8") as archivo:
                    archivo.write(letras)
        except Exception:
            pass

    def _descargar_bytes_miniatura(self, info):
        try:
            url_miniatura = info.get('thumbnail')
            if not url_miniatura:
                return None
            with urllib.request.urlopen(url_miniatura, timeout=10) as respuesta:
                return respuesta.read()
        except Exception as e:
            registrar_error("descargar_miniatura", e)
            return None

    def _recortar_imagen_cuadrada(self, datos_imagen):
        try:
            imagen = Image.open(io.BytesIO(datos_imagen)).convert("RGB")
            ancho, alto = imagen.size
            lado = min(ancho, alto)

            izquierda = (ancho - lado) // 2
            arriba = (alto - lado) // 2
            derecha = izquierda + lado
            abajo = arriba + lado

            imagen_recortada = imagen.crop((izquierda, arriba, derecha, abajo))

            buffer = io.BytesIO()
            imagen_recortada.save(buffer, format="JPEG", quality=92)
            return buffer.getvalue()
        except Exception as e:
            registrar_error("recortar_caratula", e)
            return datos_imagen

    def _parsear_tiempo(self, texto):
        texto = texto.strip()
        partes = texto.split(":")
        try:
            partes = [int(p) for p in partes]
        except ValueError:
            return None

        if len(partes) == 2:
            minutos, segundos = partes
            return minutos * 60 + segundos
        elif len(partes) == 3:
            horas, minutos, segundos = partes
            return horas * 3600 + minutos * 60 + segundos
        elif len(partes) == 1:
            return partes[0]
        return None

    def _validar_rango_recorte(self):
        inicio = self._parsear_tiempo(self.entry_recorte_inicio.get())
        fin = self._parsear_tiempo(self.entry_recorte_fin.get())

        if inicio is None or fin is None:
            return None, None, "Formato de tiempo inválido. Usa mm:ss o hh:mm:ss."
        if inicio < 0 or fin < 0:
            return None, None, "Los tiempos no pueden ser negativos."
        if fin <= inicio:
            return None, None, "El tiempo de fin debe ser mayor al de inicio."
        return inicio, fin, None

    def _recortar_clip_ffmpeg(self, ruta_entrada, inicio_seg, fin_seg):
        ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        duracion = fin_seg - inicio_seg

        base, ext = os.path.splitext(ruta_entrada)
        ruta_temp = base + "_clip" + ext

        comando_copy = [
            ffmpeg_bin, "-y",
            "-ss", str(inicio_seg), "-i", ruta_entrada,
            "-t", str(duracion),
            "-c", "copy",
            ruta_temp
        ]
        resultado = subprocess.run(comando_copy, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=flags)

        if resultado.returncode != 0 or not os.path.exists(ruta_temp) or os.path.getsize(ruta_temp) == 0:
            comando_reencode = [
                ffmpeg_bin, "-y",
                "-ss", str(inicio_seg), "-i", ruta_entrada,
                "-t", str(duracion),
                ruta_temp
            ]
            resultado = subprocess.run(comando_reencode, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=flags)
            if resultado.returncode != 0:
                raise Exception(f"ffmpeg falló al recortar: {resultado.stderr.decode('utf-8', errors='ignore')[-400:]}")

        os.remove(ruta_entrada)
        os.rename(ruta_temp, ruta_entrada)

    def _escribir_metadatos_basicos(self, ruta_archivo, info, formato_audio):
        """Escribe título, artista, álbum y fecha usando la info que ya trae
        yt-dlp, porque el resto del flujo de descarga nunca tocaba estas etiquetas."""
        titulo = info.get('title') or self.ultimo_titulo
        artista = info.get('artist') or info.get('uploader') or info.get('channel') or "Desconocido"
        album = info.get('album') or artista
        fecha_subida = info.get('upload_date') or info.get('release_date')  # formato YYYYMMDD
        fecha_id3 = None
        if fecha_subida and len(fecha_subida) == 8:
            fecha_id3 = f"{fecha_subida[0:4]}-{fecha_subida[4:6]}-{fecha_subida[6:8]}"

        try:
            if formato_audio == "mp3":
                try:
                    audio = EasyID3(ruta_archivo)
                except ID3NoHeaderError:
                    audio = EasyID3()
                    audio.save(ruta_archivo)
                    audio = EasyID3(ruta_archivo)
                audio['title'] = titulo
                audio['artist'] = artista
                audio['album'] = album
                if fecha_id3:
                    audio['date'] = fecha_id3
                audio.save()
            elif formato_audio in ("flac", "ogg"):
                from mutagen import File as MutagenFile
                audio = MutagenFile(ruta_archivo, easy=True)
                if audio is not None:
                    audio['title'] = titulo
                    audio['artist'] = artista
                    audio['album'] = album
                    if fecha_id3:
                        audio['date'] = fecha_id3
                    audio.save()
            # WAV no soporta ID3/Vorbis de forma fiable, se omite a propósito
        except Exception as e:
            registrar_error("escribir_metadatos_basicos", e)

        # Además de la etiqueta, ajustamos la fecha de creación del archivo
        # en disco, para que coincida con la fecha original de subida.
        self._establecer_fecha_creacion_archivo(ruta_archivo, fecha_subida)

    def _establecer_fecha_creacion_archivo(self, ruta_archivo, fecha_str):
        """Ajusta la fecha de creación del archivo en Windows a la fecha de
        subida original (yt-dlp la entrega como 'YYYYMMDD')."""
        if not fecha_str or len(fecha_str) != 8:
            return
        try:
            fecha_dt = datetime.datetime.strptime(fecha_str, "%Y%m%d")
        except Exception:
            return
        self._establecer_fecha_creacion_desde_datetime(ruta_archivo, fecha_dt)

    def _escribir_metadatos_video(self, ruta_archivo, info, extension_salida):
        """Intenta escribir título/artista en el contenedor (solo MP4 lo
        soporta bien con mutagen) y siempre ajusta la fecha de creación del
        archivo a la fecha de subida original, sin importar el contenedor."""
        titulo = info.get('title') or self.ultimo_titulo
        artista = info.get('artist') or info.get('uploader') or info.get('channel') or "Desconocido"
        fecha_subida = info.get('upload_date') or info.get('release_date')

        if extension_salida == "mp4":
            try:
                from mutagen import File as MutagenFile
                audio = MutagenFile(ruta_archivo, easy=True)
                if audio is not None:
                    audio['title'] = titulo
                    audio['artist'] = artista
                    audio.save()
            except Exception as e:
                registrar_error("escribir_metadatos_video", e)
        # MKV/WEBM: mutagen no etiqueta bien estos contenedores, se omite
        # a propósito, pero la fecha de creación sí se ajusta igual.

        self._establecer_fecha_creacion_archivo(ruta_archivo, fecha_subida)

    def _establecer_fecha_creacion_desde_datetime(self, ruta_archivo, fecha_dt):
        """Escribe la fecha de creación (Windows) de un archivo a partir de un
        objeto datetime ya calculado. La usan tanto la descarga (audio/video)
        como el organizador (Fase 7)."""
        if not fecha_dt:
            return
        if os.name != "nt":
            # Linux no expone una fecha de creación modificable; usamos mtime,
            # que es la fecha visible y editable en los administradores de archivos.
            marca = fecha_dt.timestamp()
            stat_actual = os.stat(ruta_archivo)
            os.utime(ruta_archivo, (stat_actual.st_atime, marca))
            return
        try:
            import ctypes.wintypes
            epoca_windows = datetime.datetime(1601, 1, 1)
            intervalos_100ns = int((fecha_dt - epoca_windows).total_seconds() * 10_000_000)
            filetime = ctypes.wintypes.FILETIME(
                intervalos_100ns & 0xFFFFFFFF,
                intervalos_100ns >> 32
            )

            GENERIC_WRITE = 0x40000000
            OPEN_EXISTING = 3
            FILE_ATTRIBUTE_NORMAL = 0x80

            handle = ctypes.windll.kernel32.CreateFileW(
                ruta_archivo, GENERIC_WRITE, 0, None,
                OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, None
            )
            if handle == -1 or handle == 0:
                return
            # El primer puntero es la fecha de CREACIÓN; dejamos acceso y
            # modificación sin tocar (None) para no alterar esas otras fechas.
            ctypes.windll.kernel32.SetFileTime(handle, ctypes.byref(filetime), None, None)
            ctypes.windll.kernel32.CloseHandle(handle)
        except Exception as e:
            registrar_error("establecer_fecha_creacion", e)

    def _a_jpeg(self, datos_imagen):
        """Convierte cualquier imagen (webp, png...) a JPEG real."""
        try:
            imagen = Image.open(io.BytesIO(datos_imagen)).convert("RGB")
            buffer = io.BytesIO()
            imagen.save(buffer, format="JPEG", quality=92)
            return buffer.getvalue()
        except Exception as e:
            registrar_error("a_jpeg", e)
            return datos_imagen

    def _embeber_caratula_video(self, ruta_video, datos_jpeg, extension):
        """Incrusta la miniatura dentro del video. MP4 vía mutagen, MKV vía ffmpeg.
        Devuelve True si se incrustó (WEBM no lo soporta bien)."""
        try:
            if extension == "mp4":
                from mutagen.mp4 import MP4, MP4Cover
                mp4 = MP4(ruta_video)
                mp4["covr"] = [MP4Cover(datos_jpeg, imagetype=MP4Cover.FORMAT_JPEG)]
                mp4.save()
                return True

            if extension == "mkv":
                ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
                base, ext = os.path.splitext(ruta_video)
                ruta_cover = base + "_cover_tmp.jpg"
                ruta_tmp = base + "_cover_tmp" + ext
                with open(ruta_cover, "wb") as f:
                    f.write(datos_jpeg)
                try:
                    comando = [
                        ffmpeg_bin, "-y", "-i", ruta_video,
                        "-attach", ruta_cover,
                        "-metadata:s:t:0", "mimetype=image/jpeg",
                        "-metadata:s:t:0", "filename=cover.jpg",
                        "-c", "copy", ruta_tmp
                    ]
                    r = subprocess.run(comando, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                       creationflags=_FLAGS_SIN_VENTANA)
                    if r.returncode == 0 and os.path.exists(ruta_tmp) and os.path.getsize(ruta_tmp) > 0:
                        os.remove(ruta_video)
                        os.rename(ruta_tmp, ruta_video)
                        return True
                    return False
                finally:
                    for p in (ruta_cover, ruta_tmp):
                        if os.path.exists(p):
                            try:
                                os.remove(p)
                            except Exception:
                                pass
        except Exception as e:
            registrar_error("embeber_caratula_video", e)
        return False

    def _embeber_caratula_mp3(self, ruta_mp3, datos_imagen):
        try:
            try:
                tags = ID3(ruta_mp3)
            except ID3NoHeaderError:
                tags = ID3()

            tags.delall("APIC")
            tags.add(APIC(
                encoding=3,
                mime="image/jpeg",
                type=3,
                desc="Cover",
                data=datos_imagen
            ))
            tags.save(ruta_mp3)
        except Exception as e:
            registrar_error("embeber_caratula", e)

    def _guardar_caratula_externa(self, ruta_base_sin_ext, datos_imagen):
        try:
            ruta_jpg = ruta_base_sin_ext + ".jpg"
            with open(ruta_jpg, "wb") as archivo:
                archivo.write(datos_imagen)
        except Exception as e:
            registrar_error("guardar_caratula_externa", e)

    def descarga_exitosa(self, url=""):
        self.registrar_historial(self.tipo_descarga.get(), self.ultimo_titulo, url)

    def descarga_error(self, mensaje):
        self.lbl_estado.config(text="Error en un enlace, continuando...")
        registrar_error("descarga", mensaje)


if __name__ == "__main__":
    if os.name == "nt" and ya_hay_una_instancia_en_ejecucion():
        try:
            root_temp = tk.Tk()
            root_temp.withdraw()
            messagebox.showwarning("Ya está en ejecución", "Centro de Medios ya está abierto.")
            root_temp.destroy()
        except Exception:
            pass
        sys.exit(0)

    app = DescargadorApp(None)
    app.root.mainloop()
