"""Persistencia del historial de descargas."""

import json

from config.paths import ARCHIVO_HISTORIAL


def cargar_historial():
    with open(ARCHIVO_HISTORIAL, "r", encoding="utf-8") as archivo:
        return json.load(archivo)


def guardar_historial(registros):
    with open(ARCHIVO_HISTORIAL, "w", encoding="utf-8") as archivo:
        json.dump(registros, archivo, ensure_ascii=False, indent=2)
