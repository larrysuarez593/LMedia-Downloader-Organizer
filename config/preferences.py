"""Lectura y escritura de preferencias de la aplicación."""

import json

from config.paths import ARCHIVO_CONFIG


def cargar_preferencias():
    with open(ARCHIVO_CONFIG, "r", encoding="utf-8") as archivo:
        return json.load(archivo)


def guardar_preferencias(preferencias):
    with open(ARCHIVO_CONFIG, "w", encoding="utf-8") as archivo:
        json.dump(preferencias, archivo, ensure_ascii=False, indent=2)
