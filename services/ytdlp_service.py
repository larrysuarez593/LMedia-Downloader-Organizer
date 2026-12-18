import json
import os
import re
import shutil
import subprocess
import sys

# --------------------------------------------------------------------------
# Integración con yt-dlp.exe (en vez de la librería yt_dlp importada en Python)
# --------------------------------------------------------------------------

# Usa yt-dlp del mismo entorno Python en ambos sistemas.
YTDLP_CMD = ([sys.executable, "--yt-dlp"] if getattr(sys, "frozen", False)
             else [sys.executable, "-m", "yt_dlp"])
if shutil.which('node'):
    YTDLP_CMD += ['--js-runtimes', 'node']

_FLAGS_SIN_VENTANA = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

_PATRON_PROGRESO_YTDLP = re.compile(
    r'\[download\]\s+(\d{1,3}(?:\.\d)?)%\s+of\s+~?([\d.]+\w+)(?:\s+at\s+([\d.]+\w+/s|Unknown speed))?(?:\s+ETA\s+([\d:]+|Unknown))?'
)


def ytdlp_version():
    """Devuelve la versión del yt-dlp.exe detectado en el sistema, o None si no se encuentra."""
    try:
        resultado = subprocess.run(
            YTDLP_CMD + ["--version"],
            capture_output=True, text=True, timeout=15, creationflags=_FLAGS_SIN_VENTANA
        )
        return resultado.stdout.strip() if resultado.returncode == 0 else None
    except Exception:
        return None


def ytdlp_extraer_info(url, args_extra=None, timeout=30):
    """Reemplaza YoutubeDL({...}).extract_info(url, download=False).
    Devuelve el mismo tipo de diccionario (title, thumbnail, uploader, duration, _type, etc.)
    que ya usa el resto del programa, porque --dump-single-json serializa el mismo info_dict interno."""
    cmd = YTDLP_CMD + ["--dump-single-json", "--no-warnings", "--skip-download"]
    if args_extra:
        cmd += args_extra
    cmd.append(url)
    resultado = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore",
        timeout=timeout, creationflags=_FLAGS_SIN_VENTANA, stdin=subprocess.DEVNULL
    )
    if resultado.returncode != 0:
        raise RuntimeError(resultado.stderr.strip() or "yt-dlp no pudo obtener información del enlace.")
    return json.loads(resultado.stdout)


def ytdlp_descargar(url, formato, outtmpl, hook_progreso=None, cancelar_evento=None,
                     ffmpeg_location=None, ratelimit=None, args_extra=None, on_pid=None):
    """Reemplaza YoutubeDL(ydl_opts).extract_info(url, download=True).
    Lanza yt-dlp.exe como subproceso, parsea su salida línea por línea para simular
    los progress_hooks originales, y respeta la cancelación desde la UI."""
    cmd = [
        *YTDLP_CMD, "--newline", "--no-warnings", "--no-color",
        "-f", formato, "-o", outtmpl,
        "--retries", "5", "--fragment-retries", "5", "--socket-timeout", "15",
        "--no-playlist",
    ]
    if ffmpeg_location:
        cmd += ["--ffmpeg-location", ffmpeg_location]
    if ratelimit:
        cmd += ["-r", str(int(ratelimit))]
    if args_extra:
        cmd += args_extra
    cmd.append(url)

    proceso = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="ignore", bufsize=1,
        creationflags=_FLAGS_SIN_VENTANA, stdin=subprocess.DEVNULL
    )
    if on_pid:
        try:
            on_pid(proceso.pid)
        except Exception:
            pass

    salida_completa = []
    try:
        for linea in proceso.stdout:
            salida_completa.append(linea)

            if cancelar_evento is not None and cancelar_evento.is_set():
                proceso.kill()
                proceso.wait()
                raise Exception("CANCELADO_POR_USUARIO")

            if hook_progreso is None:
                continue

            m = _PATRON_PROGRESO_YTDLP.search(linea)
            if m:
                pct_str, total_str, velocidad_str, eta_str = m.groups()
                hook_progreso({
                    'status': 'downloading',
                    '_pct_directo': float(pct_str),
                    '_velocidad_str': velocidad_str,
                    '_eta_str': eta_str,
                })
            elif '[download] 100%' in linea or 'has already been downloaded' in linea:
                hook_progreso({'status': 'finished', 'info_dict': {}})
    finally:
        proceso.wait()

    if proceso.returncode != 0:
        raise RuntimeError("".join(salida_completa[-15:]) or f"yt-dlp terminó con código {proceso.returncode}")

