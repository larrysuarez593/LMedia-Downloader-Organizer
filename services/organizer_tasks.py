"""Ejecución en segundo plano de búsquedas del organizador."""

import threading


class TareasOrganizador:
    def __init__(self):
        self._lock = threading.Lock()
        self._cancelar = threading.Event()
        self._estado = {'activo': False, 'progreso': 0, 'mensaje': 'Listo', 'resultado': None}

    def estado(self):
        with self._lock:
            return dict(self._estado)

    def _actualizar(self, **datos):
        with self._lock:
            self._estado.update(datos)

    def iniciar(self, funcion, *args):
        with self._lock:
            if self._estado['activo']:
                raise RuntimeError('Ya hay una búsqueda en curso.')
            self._cancelar.clear()
            self._estado = {'activo': True, 'progreso': 0, 'mensaje': 'Preparando', 'resultado': None}
        threading.Thread(target=self._ejecutar, args=(funcion, args), daemon=True).start()
        return self.estado()

    def _ejecutar(self, funcion, args):
        def progreso(indice, total, nombre):
            self._actualizar(progreso=100 * indice / max(1, total), mensaje=nombre)
        try:
            resultado = funcion(*args, cancelar=self._cancelar, progreso=progreso)
            self._actualizar(resultado=resultado, progreso=100,
                             mensaje='Cancelado' if self._cancelar.is_set() else 'Finalizado')
        except Exception as error:
            self._actualizar(mensaje=str(error), resultado=None)
        finally:
            self._actualizar(activo=False)

    def cancelar(self):
        self._cancelar.set()
        return self.estado()
