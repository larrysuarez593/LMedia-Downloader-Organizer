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

## Crear una distribución

En Windows o Linux, instala `requirements-build.txt` y ejecuta `python build_app.py`. PyInstaller genera la carpeta `dist/LMedia/`. Distribuye la carpeta completa junto al ejecutable. Cada sistema requiere su propia compilación. En Linux se necesita un motor gráfico compatible con pywebview en el equipo de destino.

El flujo **Build desktop distributions** de GitHub Actions permite solicitar compilaciones para ambos sistemas desde la pestaña Actions. Los archivos resultantes se descargan como artefactos de la ejecución.

### Paquetes de distribución

En Linux, después de ejecutar `python build_app.py`, ejecuta `python package_linux.py --version 1.0.0`. Se necesitan `dpkg` y `dpkg-deb`. Los paquetes `.deb` y `.tar.gz` se guardan en `dist/packages/`. El paquete Debian instala la aplicación en `/opt/LMedia` y añade una entrada al menú.

En Windows, distribuye la carpeta `dist/LMedia/` completa. El flujo de GitHub Actions la comprime en ZIP. Los paquetes requieren los componentes gráficos de pywebview disponibles en el sistema.
