# LMedia Downloader Organizer

Aplicación de escritorio para descargar y organizar medios, desarrollada por Larry Suárez. El proyecto está en proceso de adaptación para Windows y Linux.

## Estado

La ventana web incluye descargas, historial, organizador y ajustes. Las herramientas originales de Tkinter siguen disponibles desde el organizador.

## Requisitos

- Python 3.10 o posterior.
- Linux: `python3-venv`, `python3-tk`, `ffmpeg`, `python3-gi`, `gir1.2-gtk-3.0` y `gir1.2-webkit2-4.1` en Ubuntu reciente.
- Windows: Python 3 instalado y disponible en PATH.

## Inicio rápido

### Linux

```bash
sudo apt install python3-venv python3-tk ffmpeg python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1
chmod +x Iniciar-CentroDeMedios-Linux.sh
./Iniciar-CentroDeMedios-Linux.sh
```

### Windows

Ejecuta `Iniciar-CentroDeMedios-Windows.bat`. El primer inicio crea un entorno virtual e instala las dependencias de `requirements.txt`.

## Autor

Larry Suárez
