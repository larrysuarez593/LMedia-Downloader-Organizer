# LMedia Downloader Organizer

Aplicación de escritorio para descargar y organizar medios, desarrollada por Larry Suárez. El proyecto está en proceso de adaptación para Windows y Linux.

## Estado

La ventana web ofrece descargas e historial. El botón «Abrir organizador» abre la aplicación original de Tkinter para acceder al organizador y sus ajustes.

## Requisitos

- Python 3.10 o posterior.
- Linux: `python3-venv`, `python3-tk`, `ffmpeg` y un motor gráfico compatible con pywebview, como GTK con WebKitGTK.
- Windows: Python 3 instalado y disponible en PATH.

## Inicio rápido

### Linux

```bash
sudo apt install python3-venv python3-tk ffmpeg
chmod +x Iniciar-CentroDeMedios-Linux.sh
./Iniciar-CentroDeMedios-Linux.sh
```

### Windows

Ejecuta `Iniciar-CentroDeMedios-Windows.bat`. El primer inicio crea un entorno virtual e instala las dependencias de `requirements.txt`.

## Autor

Larry Suárez
