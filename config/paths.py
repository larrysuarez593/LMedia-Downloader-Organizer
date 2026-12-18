"""Rutas de datos compatibles con las instalaciones existentes."""

import os

CARPETA_VIDEOS = os.path.join(os.path.expanduser("~"), "Videos")
ARCHIVO_HISTORIAL = os.path.join(os.path.expanduser("~"), ".lmedia_downloaders_historial.json")
ARCHIVO_CONFIG = os.path.join(os.path.expanduser("~"), ".lmedia_downloaders_config.json")
ARCHIVO_LOG = os.path.join(os.path.expanduser("~"), ".lmedia_downloaders.log")
