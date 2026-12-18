# LMedia Downloader Organizer

Aplicación de escritorio para descargar y organizar medios, desarrollada por Larry Suárez. El proyecto está en proceso de adaptación para Windows y Linux.

## Estado

La ventana web incluye descargas, historial, organizador y ajustes. Las herramientas originales de Tkinter siguen disponibles desde el organizador.

## Requisitos

- Python 3.11 o posterior.
- Linux: `python3-venv`, `python3-tk`, `ffmpeg`, `python3-gi`, `python3-gi-cairo`, `gir1.2-gtk-3.0` y `gir1.2-webkit2-4.1` en Ubuntu reciente.
- Windows: Python 3 disponible en PATH y WebView2 Runtime para la ventana de escritorio.
- Para YouTube, instala Deno 2.3 o posterior, o Node.js 22 o posterior, disponible en PATH. yt-dlp incluye los componentes de resolución mediante `yt-dlp[default]`.

## Inicio rápido

### Linux

```bash
sudo apt install python3-venv python3-tk ffmpeg python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-webkit2-4.1
chmod +x Iniciar-CentroDeMedios-Linux.sh
./Iniciar-CentroDeMedios-Linux.sh
```

### Windows

Ejecuta `Iniciar-CentroDeMedios-Windows.bat`. El primer inicio crea un entorno virtual e instala las dependencias de `requirements.txt`.

## Autor

Larry Suárez

## Validación

Con las dependencias instaladas, ejecuta `python scripts/validate.py` y `node --check web/app.js`. La validación local usa archivos temporales y un servidor local. El flujo **Validate desktop services** ejecuta estas comprobaciones en Windows y Linux cuando se suben cambios a GitHub.

## Distribuciones

El flujo **Build desktop packages** genera artefactos después de una validación correcta de la rama `main`. También se puede iniciar desde Actions. Windows recibe un ZIP con `LMedia.exe` y su carpeta de dependencias. Linux recibe un `.tar.gz` y un `.deb` para Debian/Ubuntu con GTK y WebKitGTK.

Para compilar localmente en cada sistema, instala `requirements-build.txt` y ejecuta `python build_app.py`. Los paquetes aparecen en `dist/packages/`. En Linux se necesitan PyGObject, GTK, WebKitGTK y `dpkg-deb` disponibles durante la compilación. En Windows se necesita WebView2 Runtime para ejecutar la aplicación.

Los artefactos de Actions se descargan desde la ejecución correspondiente. Para YouTube se requiere Deno o Node.js compatible en el equipo de destino.
