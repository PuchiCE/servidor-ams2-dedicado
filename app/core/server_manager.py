"""
app/core/server_manager.py — Gestión del proceso del servidor dedicado AMS2.

Responsabilidades:
  1. Lanzar el ejecutable (.exe) como subproceso sin bloquear FastAPI.
  2. Capturar stdout/stderr en tiempo real con asyncio.
  3. Mantener un buffer circular de los últimos N mensajes de log.
  4. Transmitir los mensajes a todos los clientes WebSocket conectados.
  5. Gestionar el estado del servidor (STOPPED / STARTING / RUNNING / STOPPING).

Arquitectura de la captura de logs:
  [Proceso AMS2] --> stdout --> [_read_stdout_loop] --> [deque buffer]
                                                     --> [broadcast a WS clients]
"""

import asyncio
import logging
from collections import deque
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional

from fastapi import WebSocket

logger = logging.getLogger(__name__)


# ===========================================================
# Estado del servidor
# ===========================================================

class ServerStatus(str, Enum):
    STOPPED = "STOPPED"
    STARTING = "STARTING"
    RUNNING = "RUNNING"
    STOPPING = "STOPPING"
    ERROR = "ERROR"


# ===========================================================
# Gestor de conexiones WebSocket
# ===========================================================

class WebSocketConnectionManager:
    """
    Mantiene la lista de clientes WebSocket activos y permite
    enviar mensajes a todos ellos simultáneamente (broadcast).
    """

    def __init__(self) -> None:
        self._active: list[WebSocket] = []

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._active.append(ws)
        logger.debug(f"[WS] Cliente conectado. Total activos: {len(self._active)}")

    def disconnect(self, ws: WebSocket) -> None:
        if ws in self._active:
            self._active.remove(ws)
        logger.debug(f"[WS] Cliente desconectado. Total activos: {len(self._active)}")

    async def broadcast(self, message: dict) -> None:
        """Envía un mensaje JSON a todos los clientes conectados."""
        dead: list[WebSocket] = []
        for ws in self._active:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)

    @property
    def client_count(self) -> int:
        return len(self._active)


# ===========================================================
# Gestor del Servidor AMS2
# ===========================================================

class AMS2ServerManager:
    """
    Controlador singleton para el proceso del servidor dedicado de AMS2.

    Debe instanciarse una sola vez al arrancar la app (en main.py)
    y mantenerse como estado global accesible desde los endpoints.
    """

    # Número de líneas de log a conservar en el buffer (para nuevos clientes WS)
    LOG_BUFFER_SIZE = 500

    def __init__(self, exe_path: Path) -> None:
        self.exe_path = exe_path
        self.status: ServerStatus = ServerStatus.STOPPED

        # El proceso asyncio activo (None si el servidor está parado)
        self._process: Optional[asyncio.subprocess.Process] = None

        # Buffer circular con los últimos LOG_BUFFER_SIZE mensajes
        self._log_buffer: deque[dict] = deque(maxlen=self.LOG_BUFFER_SIZE)

        # Gestor de conexiones WebSocket
        self.ws_manager = WebSocketConnectionManager()

        # Task asyncio que lee stdout (para poder cancelarla al parar el servidor)
        self._stdout_task: Optional[asyncio.Task] = None
        self._stderr_task: Optional[asyncio.Task] = None

        # Tiempo de inicio del proceso
        self._started_at: Optional[datetime] = None

        logger.info(f"[ServerManager] Inicializado. EXE: {self.exe_path}")

    # ----------------------------------------------------------
    # Control del proceso
    # ----------------------------------------------------------

    async def start(self) -> dict:
        """
        Lanza el servidor AMS2 como subproceso asíncrono.
        No bloquea: retorna inmediatamente tras crear el proceso.
        """
        if self._process is not None and self._process.returncode is None:
            return {"success": False, "message": "El servidor ya está en ejecución."}

        if not self.exe_path.exists():
            self.status = ServerStatus.ERROR
            msg = f"Ejecutable no encontrado: {self.exe_path}"
            logger.error(f"[ServerManager] {msg}")
            return {"success": False, "message": msg}

        try:
            self.status = ServerStatus.STARTING
            await self._broadcast_status_change()

            # Lanzar el proceso sin bloquear el event loop
            # cwd = directorio del .exe para que encuentre sus archivos relativos
            self._process = await asyncio.create_subprocess_exec(
                str(self.exe_path),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=str(self.exe_path.parent),
            )

            self._started_at = datetime.now()
            self.status = ServerStatus.RUNNING

            # Iniciar las tasks de captura en background
            self._stdout_task = asyncio.create_task(
                self._read_stream_loop(self._process.stdout, "OUT"),
                name="ams2_stdout_reader",
            )
            self._stderr_task = asyncio.create_task(
                self._read_stream_loop(self._process.stderr, "ERR"),
                name="ams2_stderr_reader",
            )

            # Task que espera a que el proceso termine (para actualizar el estado)
            asyncio.create_task(self._wait_for_exit(), name="ams2_exit_watcher")

            await self._broadcast_status_change()
            msg = f"Servidor iniciado. PID: {self._process.pid}"
            logger.info(f"[ServerManager] {msg}")
            return {"success": True, "message": msg, "pid": self._process.pid}

        except Exception as e:
            self.status = ServerStatus.ERROR
            msg = f"Error al iniciar el servidor: {e}"
            logger.exception(f"[ServerManager] {msg}")
            return {"success": False, "message": msg}

    async def stop(self, force: bool = False) -> dict:
        """
        Detiene el proceso del servidor.
        - force=False: envía SIGTERM (apagado limpio).
        - force=True: envía SIGKILL (terminación inmediata).
        """
        if self._process is None or self._process.returncode is not None:
            return {"success": False, "message": "El servidor no está en ejecución."}

        try:
            self.status = ServerStatus.STOPPING
            await self._broadcast_status_change()

            if force:
                self._process.kill()
                logger.warning("[ServerManager] Proceso terminado forzosamente (KILL).")
            else:
                self._process.terminate()
                logger.info("[ServerManager] Señal de terminación enviada (TERM).")

            # Esperar un máximo de 15 segundos para que termine limpiamente
            try:
                await asyncio.wait_for(self._process.wait(), timeout=15.0)
            except asyncio.TimeoutError:
                logger.warning("[ServerManager] Timeout esperando cierre limpio. Forzando KILL.")
                self._process.kill()
                await self._process.wait()

            return {"success": True, "message": "Servidor detenido correctamente."}

        except Exception as e:
            msg = f"Error al detener el servidor: {e}"
            logger.exception(f"[ServerManager] {msg}")
            return {"success": False, "message": msg}

    async def restart(self) -> dict:
        """Para y vuelve a iniciar el servidor."""
        stop_result = await self.stop()
        if not stop_result.get("success") and "no está en ejecución" not in stop_result.get("message", ""):
            return stop_result

        # Pequeña pausa para asegurar que el socket del servidor se libera
        await asyncio.sleep(2)
        return await self.start()

    # ----------------------------------------------------------
    # Captura de stdout/stderr
    # ----------------------------------------------------------

    async def _read_stream_loop(
        self, stream: Optional[asyncio.StreamReader], stream_type: str
    ) -> None:
        """
        Loop asíncrono que lee el stream línea a línea.
        Cada línea se añade al buffer y se transmite por WebSocket.
        """
        if stream is None:
            return

        logger.debug(f"[ServerManager] Iniciando lectura de {stream_type}.")
        try:
            async for raw_line in stream:
                line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
                if not line:
                    continue

                log_entry = {
                    "type": "log",
                    "stream": stream_type,
                    "message": line,
                    "timestamp": datetime.now().isoformat(),
                }

                self._log_buffer.append(log_entry)
                await self.ws_manager.broadcast(log_entry)

        except asyncio.CancelledError:
            logger.debug(f"[ServerManager] Lectura de {stream_type} cancelada.")
        except Exception as e:
            logger.error(f"[ServerManager] Error leyendo {stream_type}: {e}")
        finally:
            logger.debug(f"[ServerManager] Stream {stream_type} cerrado.")

    async def _wait_for_exit(self) -> None:
        """Espera a que el proceso AMS2 termine y actualiza el estado."""
        if self._process is None:
            return
        await self._process.wait()

        exit_code = self._process.returncode
        self.status = ServerStatus.STOPPED
        self._started_at = None

        msg = f"Proceso AMS2 terminado. Código de salida: {exit_code}"
        logger.info(f"[ServerManager] {msg}")

        # Notificar a los clientes WS que el servidor se detuvo
        await self._broadcast_status_change(extra={"exit_code": exit_code})

    # ----------------------------------------------------------
    # WebSocket
    # ----------------------------------------------------------

    async def connect_websocket(self, ws: WebSocket) -> None:
        """
        Acepta una nueva conexión WebSocket y envía el historial del buffer
        para que el cliente vea los logs anteriores a su conexión.
        """
        await self.ws_manager.connect(ws)

        # Enviar el estado actual del servidor
        await ws.send_json(self._build_status_payload())

        # Enviar el buffer de logs histórico
        for log_entry in list(self._log_buffer):
            try:
                await ws.send_json(log_entry)
            except Exception:
                break

    async def disconnect_websocket(self, ws: WebSocket) -> None:
        self.ws_manager.disconnect(ws)

    async def _broadcast_status_change(self, extra: Optional[dict] = None) -> None:
        """Notifica a todos los clientes WS que el estado del servidor cambió."""
        payload = self._build_status_payload()
        if extra:
            payload.update(extra)
        await self.ws_manager.broadcast(payload)

    def _build_status_payload(self) -> dict:
        return {
            "type": "status",
            "status": self.status.value,
            "pid": self._process.pid if self._process and self._process.returncode is None else None,
            "started_at": self._started_at.isoformat() if self._started_at else None,
            "timestamp": datetime.now().isoformat(),
        }

    # ----------------------------------------------------------
    # Estado y utilidades
    # ----------------------------------------------------------

    def get_status(self) -> dict:
        """Devuelve el estado actual del servidor para la API REST."""
        return {
            "status": self.status.value,
            "pid": self._process.pid if self._process and self._process.returncode is None else None,
            "started_at": self._started_at.isoformat() if self._started_at else None,
            "ws_clients": self.ws_manager.client_count,
            "log_buffer_size": len(self._log_buffer),
            "exe_path": str(self.exe_path),
            "exe_exists": self.exe_path.exists(),
        }

    def get_log_history(self, limit: int = 100) -> list[dict]:
        """Devuelve los últimos `limit` mensajes del buffer de logs."""
        buffer_list = list(self._log_buffer)
        return buffer_list[-limit:]

    @property
    def is_running(self) -> bool:
        return self._process is not None and self._process.returncode is None


# ===========================================================
# Instancia singleton global
# (se inicializa en main.py con la ruta del .env)
# ===========================================================
_server_manager_instance: Optional[AMS2ServerManager] = None


def get_server_manager() -> AMS2ServerManager:
    """
    Dependencia de FastAPI para obtener el singleton del ServerManager.

    Uso en un router:
        async def my_endpoint(mgr: AMS2ServerManager = Depends(get_server_manager)):
            ...
    """
    if _server_manager_instance is None:
        raise RuntimeError(
            "ServerManager no inicializado. "
            "Llama a init_server_manager() en el lifespan de FastAPI."
        )
    return _server_manager_instance


def init_server_manager(exe_path: Path) -> AMS2ServerManager:
    """Inicializa el singleton. Llamar una sola vez en el arranque de la app."""
    global _server_manager_instance
    _server_manager_instance = AMS2ServerManager(exe_path)
    return _server_manager_instance
