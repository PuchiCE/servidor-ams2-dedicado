"""
app/api/server.py — Router FastAPI para el módulo de control del servidor.

Endpoints REST:
  GET  /api/server/status          → Estado actual del proceso
  POST /api/server/start           → Iniciar el servidor
  POST /api/server/stop            → Detener el servidor (limpio)
  POST /api/server/stop/force      → Detener el servidor (forzado)
  POST /api/server/restart         → Reiniciar el servidor
  GET  /api/server/logs            → Historial del buffer de logs
  GET  /api/server/config          → Leer server.cfg
  PUT  /api/server/config          → Actualizar server.cfg
  GET  /api/server/rotate          → Leer sms_rotate.cfg
  PUT  /api/server/rotate          → Actualizar sms_rotate.cfg

WebSocket:
  WS   /ws/console                 → Stream de logs en tiempo real
"""

import logging
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, HTTPException

from config import settings
from app.core.server_manager import AMS2ServerManager, get_server_manager
from app.core.config_parser import (
    get_server_config_dict,
    update_server_cfg,
    update_rotate_cfg,
    load_rotate_cfg,
)
from app.schemas.server_schema import (
    ServerStatusResponse,
    ServerActionResponse,
    ServerConfigResponse,
    ServerConfigUpdateRequest,
    ServerConfigUpdateResponse,
    LogHistoryResponse,
    LogEntry,
    RotateConfigResponse,
    RotateConfigUpdateRequest,
)

logger = logging.getLogger(__name__)

# Router con prefijo /api/server
router = APIRouter(prefix="/api/server", tags=["Server Control"])

# Router WebSocket (sin prefijo /api porque los WS tienen ruta propia)
ws_router = APIRouter(tags=["WebSocket Console"])


# ===========================================================
# ENDPOINTS REST — Control del proceso
# ===========================================================

@router.get(
    "/status",
    response_model=ServerStatusResponse,
    summary="Estado actual del servidor",
)
async def get_status(
    mgr: AMS2ServerManager = Depends(get_server_manager),
) -> ServerStatusResponse:
    """
    Devuelve el estado actual del proceso del servidor AMS2:
    si está corriendo, el PID, cuándo arrancó y cuántos clientes
    WebSocket están conectados a la consola.
    """
    return ServerStatusResponse(**mgr.get_status())


@router.post(
    "/start",
    response_model=ServerActionResponse,
    summary="Iniciar el servidor AMS2",
)
async def start_server(
    mgr: AMS2ServerManager = Depends(get_server_manager),
) -> ServerActionResponse:
    """
    Lanza el ejecutable del servidor AMS2 como proceso en background.
    Si ya está corriendo, devuelve un error informativo (no excepciona).
    """
    result = await mgr.start()
    return ServerActionResponse(**result)


@router.post(
    "/stop",
    response_model=ServerActionResponse,
    summary="Detener el servidor (cierre limpio)",
)
async def stop_server(
    mgr: AMS2ServerManager = Depends(get_server_manager),
) -> ServerActionResponse:
    """
    Envía una señal de terminación limpia al proceso (SIGTERM en Linux,
    TerminateProcess en Windows). Espera hasta 15 segundos.
    """
    result = await mgr.stop(force=False)
    return ServerActionResponse(**result)


@router.post(
    "/stop/force",
    response_model=ServerActionResponse,
    summary="Detener el servidor (forzado)",
)
async def force_stop_server(
    mgr: AMS2ServerManager = Depends(get_server_manager),
) -> ServerActionResponse:
    """
    Fuerza la terminación inmediata del proceso (SIGKILL / TerminateProcess).
    Usar solo si el cierre limpio no responde.
    """
    result = await mgr.stop(force=True)
    return ServerActionResponse(**result)


@router.post(
    "/restart",
    response_model=ServerActionResponse,
    summary="Reiniciar el servidor",
)
async def restart_server(
    mgr: AMS2ServerManager = Depends(get_server_manager),
) -> ServerActionResponse:
    """Para el servidor y lo vuelve a iniciar. Espera 2 segundos entre ambas operaciones."""
    result = await mgr.restart()
    return ServerActionResponse(**result)


# ===========================================================
# ENDPOINTS REST — Logs del buffer
# ===========================================================

@router.get(
    "/logs",
    response_model=LogHistoryResponse,
    summary="Historial de logs del buffer",
)
async def get_log_history(
    limit: int = 100,
    mgr: AMS2ServerManager = Depends(get_server_manager),
) -> LogHistoryResponse:
    """
    Devuelve las últimas `limit` líneas del buffer circular de logs.
    Máximo 500 líneas (tamaño del buffer).
    """
    limit = min(limit, 500)
    entries_raw = mgr.get_log_history(limit)
    entries = [LogEntry(**e) for e in entries_raw]
    return LogHistoryResponse(entries=entries, total=len(entries))


# ===========================================================
# ENDPOINTS REST — Configuración server.cfg
# ===========================================================

@router.get(
    "/config",
    response_model=ServerConfigResponse,
    summary="Leer server.cfg",
)
async def get_server_config() -> ServerConfigResponse:
    """
    Lee y devuelve todos los valores de server.cfg como diccionario.
    Si el archivo no existe, devuelve un dict vacío con file_exists=False.
    """
    config_dir = settings.ams2_server_config_dir
    cfg_path = settings.server_cfg_path

    config = await get_server_config_dict(config_dir)

    return ServerConfigResponse(
        config=config,
        file_path=str(cfg_path),
        file_exists=cfg_path.exists(),
    )


@router.put(
    "/config",
    response_model=ServerConfigUpdateResponse,
    summary="Actualizar server.cfg",
)
async def update_server_config(
    body: ServerConfigUpdateRequest,
) -> ServerConfigUpdateResponse:
    """
    Aplica los cambios del body a server.cfg y guarda el archivo.
    Crea automáticamente un backup (.cfg.bak) antes de sobreescribir.

    Ejemplo:
    ```json
    {
        "updates": {
            "SERVER_NAME": "TEAM NO GRIP MOTORSPORT",
            "MAX_PLAYERS": "24"
        }
    }
    ```
    """
    if not body.updates:
        raise HTTPException(status_code=400, detail="El campo 'updates' no puede estar vacío.")

    result = await update_server_cfg(settings.ams2_server_config_dir, body.updates)
    return ServerConfigUpdateResponse(**result)


# ===========================================================
# ENDPOINTS REST — Configuración sms_rotate.cfg
# ===========================================================

@router.get(
    "/rotate",
    response_model=RotateConfigResponse,
    summary="Leer sms_rotate.cfg",
)
async def get_rotate_config() -> RotateConfigResponse:
    """
    Lee y devuelve todos los valores de sms_rotate.cfg.
    """
    rotate_path = settings.sms_rotate_cfg_path
    parser = await load_rotate_cfg(settings.ams2_server_config_dir)

    return RotateConfigResponse(
        config=parser.get_all(),
        file_path=str(rotate_path),
        file_exists=rotate_path.exists(),
    )


@router.put(
    "/rotate",
    response_model=ServerConfigUpdateResponse,
    summary="Actualizar sms_rotate.cfg",
)
async def update_rotate_config(
    body: RotateConfigUpdateRequest,
) -> ServerConfigUpdateResponse:
    """
    Aplica cambios a sms_rotate.cfg y guarda el archivo.
    """
    if not body.updates:
        raise HTTPException(status_code=400, detail="El campo 'updates' no puede estar vacío.")

    result = await update_rotate_cfg(settings.ams2_server_config_dir, body.updates)
    return ServerConfigUpdateResponse(**result)


# ===========================================================
# WEBSOCKET — Consola en tiempo real
# ===========================================================

@ws_router.websocket("/ws/console")
async def websocket_console(
    websocket: WebSocket,
    mgr: AMS2ServerManager = Depends(get_server_manager),
) -> None:
    """
    Endpoint WebSocket para la consola en tiempo real.

    Al conectar:
      1. Recibe el estado actual del servidor.
      2. Recibe el historial del buffer de logs (hasta 500 líneas).
      3. Recibe cada nueva línea de stdout/stderr en tiempo real.

    El cliente debe mantenerse conectado; al cerrar la pestaña,
    la conexión se limpia automáticamente.

    Protocolo de mensajes recibidos:
      { "type": "status", "status": "RUNNING", "pid": 1234, ... }
      { "type": "log", "stream": "OUT", "message": "...", "timestamp": "..." }
    """
    await mgr.connect_websocket(websocket)
    client_host = websocket.client.host if websocket.client else "unknown"
    logger.info(f"[WS Console] Cliente conectado: {client_host}")

    try:
        # Mantener la conexión abierta. El servidor envía mensajes;
        # el cliente puede enviar pings o comandos futuros.
        while True:
            # Esperamos mensajes del cliente (ej: pings para keepalive)
            data = await websocket.receive_text()
            # Por ahora, ignoramos los mensajes del cliente
            # En fases posteriores aquí se procesarán comandos de chat
            logger.debug(f"[WS Console] Mensaje del cliente: {data[:50]}")
    except WebSocketDisconnect:
        logger.info(f"[WS Console] Cliente desconectado: {client_host}")
    except Exception as e:
        logger.error(f"[WS Console] Error inesperado: {e}")
    finally:
        await mgr.disconnect_websocket(websocket)
