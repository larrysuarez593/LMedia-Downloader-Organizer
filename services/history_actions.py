"""Acciones sobre registros del historial."""

import csv
import json
import uuid
from pathlib import Path

from services.history_store import cargar_historial, guardar_historial


def registros_actuales():
    try:
        return cargar_historial()
    except FileNotFoundError:
        return []


def eliminar_registro(identificador):
    registros = registros_actuales()
    guardar_historial([r for r in registros if r.get('id') != identificador])


def exportar(ruta):
    registros = registros_actuales()
    destino = Path(ruta)
    if destino.suffix.lower() == '.csv':
        with destino.open('w', encoding='utf-8', newline='') as archivo:
            escritor = csv.DictWriter(archivo, fieldnames=['id', 'tipo', 'titulo', 'fecha', 'url', 'ruta', 'carpeta'], extrasaction='ignore')
            escritor.writeheader()
            escritor.writerows(registros)
    else:
        destino.write_text(json.dumps(registros, ensure_ascii=False, indent=2), encoding='utf-8')


def importar(ruta):
    origen = Path(ruta)
    with origen.open(encoding='utf-8-sig', newline='') as archivo:
        nuevos = list(csv.DictReader(archivo)) if origen.suffix.lower() == '.csv' else json.load(archivo)
    if not isinstance(nuevos, list) or any(not isinstance(r, dict) or not r.get('titulo') for r in nuevos):
        raise ValueError('El archivo no contiene un historial válido.')
    registros = registros_actuales()
    existentes = {(r.get('url'), r.get('titulo')) for r in registros}
    cantidad = 0
    for registro in nuevos:
        clave = (registro.get('url'), registro.get('titulo'))
        if clave in existentes:
            continue
        registros.append({**registro, 'id': uuid.uuid4().hex})
        existentes.add(clave)
        cantidad += 1
    guardar_historial(registros[:200])
    return cantidad
