"""Genera una distribución para el sistema donde se ejecuta."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    separador = os.pathsep
    comando = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir",
               "--name", "LMedia", "--add-data", f"{ROOT / 'web'}{separador}web",
               "--hidden-import", "centro_de_medios"]
    for paquete in ("webview", "yt_dlp", "imageio_ffmpeg", "tkinterdnd2"):
        comando.extend(["--collect-all", paquete])
    comando.append(str(ROOT / "app_web.py"))
    subprocess.run(comando, cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
