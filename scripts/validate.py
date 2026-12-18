"""Comprueba servicios locales sin abrir ventanas ni usar datos del usuario."""

import functools
import http.server
import os
import sys
import tempfile
import threading
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    with tempfile.TemporaryDirectory() as temporal:
        os.environ['HOME'] = temporal
        os.environ['USERPROFILE'] = temporal
        from config.preferences import guardar_preferencias, cargar_preferencias
        from services.history_actions import registros_actuales
        from services.web_downloads import DescargasWeb
        from services.web_organizer import OrganizadorWeb
        import app_web

        base = Path(temporal)
        guardar_preferencias({'tema_web': 'claro'})
        assert cargar_preferencias()['tema_web'] == 'claro'
        origen = base / 'sample.wav'
        with wave.open(str(origen), 'wb') as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(8000)
            audio.writeframes(b'\0\0' * 8000)
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=temporal)
        with http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler) as servidor:
            threading.Thread(target=servidor.serve_forever, daemon=True).start()
            descarga = DescargasWeb()
            descarga.iniciar_cola([f'http://127.0.0.1:{servidor.server_port}/sample.wav'],
                                 str(base / 'downloads'), {'tipo': 'audio', 'formato': 'mp3'})
            limite = time.monotonic() + 90
            while descarga.estado()['activo'] and time.monotonic() < limite:
                time.sleep(.1)
            servidor.shutdown()
        assert descarga.estado()['mensaje'] == 'Cola completada', descarga.estado()
        assert len(registros_actuales()) == 1
        organizador = OrganizadorWeb()
        organizador.iniciar(temporal, 'convertir')
        limite = time.monotonic() + 90
        while organizador.estado()['activo'] and time.monotonic() < limite:
            time.sleep(.1)
        assert (base / 'LMedia_convertir' / 'sample.mp3').is_file(), organizador.estado()
        assert not app_web.API().estado()['activo']
        print('Servicios locales correctos')


if __name__ == '__main__':
    main()
