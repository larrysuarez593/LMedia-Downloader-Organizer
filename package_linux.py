"""Empaqueta la distribución de PyInstaller para Linux."""

import argparse
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def empaquetar(version):
    origen = ROOT / 'dist' / 'LMedia'
    if not (origen / 'LMedia').is_file():
        raise FileNotFoundError('Genera primero dist/LMedia con build_app.py.')
    arquitectura = subprocess.check_output(['dpkg', '--print-architecture'], text=True).strip()
    salida = ROOT / 'dist' / 'packages'
    salida.mkdir(exist_ok=True)
    with tarfile.open(salida / f'LMedia-{version}-linux-{arquitectura}.tar.gz', 'w:gz') as archivo:
        archivo.add(origen, arcname='LMedia')
    with tempfile.TemporaryDirectory() as temporal:
        raiz = Path(temporal) / 'package'
        control = raiz / 'DEBIAN'
        control.mkdir(parents=True)
        (control / 'control').write_text(
            f'Package: lmedia-downloader-organizer\nVersion: {version}\nArchitecture: {arquitectura}\n'
            'Maintainer: Larry Suarez\nSection: multimedia\nPriority: optional\n'
            'Description: Aplicación de descarga y organización de medios\n', encoding='utf-8')
        shutil.copytree(origen, raiz / 'opt' / 'LMedia', symlinks=True)
        binario = raiz / 'usr' / 'bin' / 'lmedia'
        binario.parent.mkdir(parents=True)
        binario.write_text('#!/bin/sh\nexec /opt/LMedia/LMedia "$@"\n', encoding='utf-8')
        binario.chmod(0o755)
        escritorio = raiz / 'usr' / 'share' / 'applications' / 'lmedia.desktop'
        escritorio.parent.mkdir(parents=True)
        escritorio.write_text('[Desktop Entry]\nType=Application\nName=LMedia Downloader Organizer\n'
                              'Exec=lmedia\nTerminal=false\nCategories=AudioVideo;Utility;\n', encoding='utf-8')
        subprocess.run(['dpkg-deb', '--build', '--root-owner-group', str(raiz),
                        str(salida / f'lmedia-downloader-organizer_{version}_{arquitectura}.deb')], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--version', default='1.0.0')
    empaquetar(parser.parse_args().version)
