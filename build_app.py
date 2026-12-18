"""Compila y empaqueta LMedia para el sistema anfitrión."""

import argparse
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def compilar():
    comando = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onedir',
               '--name', 'LMedia', '--add-data', f"{ROOT / 'web'}{os.pathsep}web",
               '--hidden-import', 'centro_de_medios']
    for paquete in ('webview', 'yt_dlp', 'yt_dlp_ejs', 'imageio_ffmpeg', 'tkinterdnd2', 'syncedlyrics'):
        comando.extend(['--collect-all', paquete])
    if sys.platform.startswith('linux'):
        for modulo in ('webview.platforms.gtk', 'gi.repository.Gtk', 'gi.repository.WebKit2', 'gi.repository.Gdk'):
            comando.extend(['--hidden-import', modulo])
    comando.append(str(ROOT / 'app_web.py'))
    subprocess.run(comando, cwd=ROOT, check=True)


def empaquetar(version):
    origen = ROOT / 'dist' / 'LMedia'
    salida = ROOT / 'dist' / 'packages'
    salida.mkdir(exist_ok=True)
    if sys.platform == 'win32':
        shutil.make_archive(str(salida / f'LMedia-{version}-windows'), 'zip', origen.parent, origen.name)
        return
    if not sys.platform.startswith('linux'):
        raise RuntimeError('Solo se admiten Windows y Linux.')
    arquitectura = subprocess.check_output(['dpkg', '--print-architecture'], text=True).strip()
    with tarfile.open(salida / f'LMedia-{version}-linux-{arquitectura}.tar.gz', 'w:gz') as archivo:
        archivo.add(origen, arcname='LMedia')
    with tempfile.TemporaryDirectory() as temporal:
        raiz = Path(temporal) / 'package'
        control = raiz / 'DEBIAN'
        control.mkdir(parents=True)
        (control / 'control').write_text(
            f'Package: lmedia-downloader-organizer\nVersion: {version}\nArchitecture: {arquitectura}\n'
            'Maintainer: Larry Suarez\nSection: sound\nPriority: optional\n'
            'Depends: libgtk-3-0 | libgtk-3-0t64, libwebkit2gtk-4.1-0\n'
            'Description: Aplicación de descarga y organización de medios\n', encoding='utf-8')
        shutil.copytree(origen, raiz / 'opt' / 'LMedia', symlinks=True)
        lanzador = raiz / 'usr' / 'bin' / 'lmedia'
        lanzador.parent.mkdir(parents=True)
        lanzador.write_text('#!/bin/sh\nexec /opt/LMedia/LMedia "$@"\n', encoding='utf-8')
        lanzador.chmod(0o755)
        escritorio = raiz / 'usr' / 'share' / 'applications' / 'lmedia.desktop'
        escritorio.parent.mkdir(parents=True)
        escritorio.write_text('[Desktop Entry]\nType=Application\nName=LMedia Downloader Organizer\n'
                              'Exec=lmedia\nTerminal=false\nCategories=AudioVideo;Utility;\n', encoding='utf-8')
        subprocess.run(['dpkg-deb', '--build', '--root-owner-group', str(raiz),
                        str(salida / f'lmedia-downloader-organizer_{version}_{arquitectura}.deb')], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--version', default='1.0.0')
    args = parser.parse_args()
    compilar()
    empaquetar(args.version)
