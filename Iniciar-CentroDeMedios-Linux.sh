#!/usr/bin/env bash
set -e
cd "$(dirname "$(readlink -f "$0")")"

if ! command -v python3 >/dev/null 2>&1; then
    zenity --error --text="Instala Python 3 para continuar." 2>/dev/null || echo "Instala Python 3 para continuar."
    read -r -p "Pulsa Enter para cerrar..."
    exit 1
fi

if [ ! -d .venv ]; then
    python3 -m venv .venv || {
        echo "No se pudo crear el entorno. Instala python3-venv y python3-tk con:"
        echo "sudo apt install python3-venv python3-tk ffmpeg"
        read -r -p "Pulsa Enter para cerrar..."
        exit 1
    }
    .venv/bin/python -m pip install --upgrade pip
    .venv/bin/python -m pip install -r requirements.txt
fi

.venv/bin/python -m pip install -r requirements.txt
# GTK y WebKitGTK se instalan con el Python del sistema en Debian y Ubuntu.
if [ -d /usr/lib/python3/dist-packages ]; then
    export PYTHONPATH="/usr/lib/python3/dist-packages${PYTHONPATH:+:$PYTHONPATH}"
fi
exec .venv/bin/python app_web.py
