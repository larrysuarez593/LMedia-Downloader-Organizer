"""Helpers para integrar Centro de Medios con el sistema operativo."""

import os
import subprocess
import sys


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
    """Resuelve recursos tanto desde el código como desde un paquete compilado."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel_path)
