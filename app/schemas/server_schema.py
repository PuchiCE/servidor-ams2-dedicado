"""
app/schemas/server_schema.py — Modelos Pydantic para el módulo del servidor.

Validan y documentan los datos de entrada y salida de la API.
"""

from typing import Any, Optional
from pydantic import BaseModel, Field


# ----------------------------------------------------------
# Respuestas de estado del servidor
# ----------------------------------------------------------

class ServerStatusResponse(BaseModel):
    """Estado actual del proceso del servidor AMS2."""
    status: str = Field(description="STOPPED | STARTING | RUNNING | STOPPING | ERROR")
    pid: Optional[int] = Field(default=None, description="PID del proceso si está activo")
    started_at: Optional[str] = Field(default=None, description="ISO 8601 del momento de arranque")
    ws_clients: int = Field(description="Clientes WebSocket conectados a la consola")
    log_buffer_size: int = Field(description="Líneas de log en el buffer circular")
    exe_path: str = Field(description="Ruta al ejecutable configurada")
    exe_exists: bool = Field(description="Si el ejecutable existe en la ruta configurada")


class ServerActionResponse(BaseModel):
    """Respuesta a una acción de control (start/stop/restart)."""
    success: bool
    message: str
    pid: Optional[int] = None


# ----------------------------------------------------------
# Configuración del servidor (server.cfg)
# ----------------------------------------------------------

class ServerConfigResponse(BaseModel):
    """
    Todos los valores de server.cfg como diccionario clave-valor.
    Al ser un formato libre, usamos dict para máxima compatibilidad.
    """
    config: dict[str, str]
    file_path: str
    file_exists: bool


class ServerConfigUpdateRequest(BaseModel):
    """
    Solicitud para actualizar valores en server.cfg.

    Ejemplo de body JSON:
    {
        "updates": {
            "SERVER_NAME": "TEAM NO GRIP MOTORSPORT",
            "PASSWORD": "nuevaclave",
            "MAX_PLAYERS": "24"
        }
    }
    """
    updates: dict[str, Any] = Field(
        description="Diccionario de clave:valor a escribir en server.cfg"
    )


class ServerConfigUpdateResponse(BaseModel):
    success: bool
    updated_keys: list[str]
    file: str


# ----------------------------------------------------------
# Logs en buffer
# ----------------------------------------------------------

class LogEntry(BaseModel):
    """Una línea de log del proceso AMS2."""
    type: str = "log"
    stream: str = Field(description="OUT (stdout) o ERR (stderr)")
    message: str
    timestamp: str


class LogHistoryResponse(BaseModel):
    """Historial de logs del buffer circular."""
    entries: list[LogEntry]
    total: int


# ----------------------------------------------------------
# Rotación de pistas (sms_rotate.cfg)
# ----------------------------------------------------------

class RotateConfigResponse(BaseModel):
    """Valores de sms_rotate.cfg."""
    config: dict[str, str]
    file_path: str
    file_exists: bool


class RotateConfigUpdateRequest(BaseModel):
    """Solicitud para actualizar sms_rotate.cfg."""
    updates: dict[str, Any]
