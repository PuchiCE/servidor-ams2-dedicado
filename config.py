"""
config.py — Configuración global centralizada del AMS2 Control Center.

Usa pydantic-settings para cargar y validar las variables del archivo .env.
Accede desde cualquier módulo haciendo: from config import settings
"""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    """
    Modelo de configuración validado automáticamente desde el archivo .env.
    Si una variable requerida falta, la app falla al arrancar con un error claro.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # Ignora variables extra en el .env
    )

    # --- Rutas del Servidor AMS2 ---
    ams2_server_exe_path: Path = Field(
        default=Path("C:/AMS2DedicatedServer/Automobilista 2 Dedicated Server.exe"),
        description="Ruta completa al ejecutable del servidor dedicado.",
    )
    ams2_server_config_dir: Path = Field(
        default=Path("C:/AMS2DedicatedServer/"),
        description="Directorio con server.cfg y sms_rotate.cfg.",
    )
    ams2_results_dir: Path = Field(
        default=Path("C:/AMS2DedicatedServer/Results/"),
        description="Directorio donde AMS2 vuelca los JSON de resultados.",
    )

    # --- Discord Webhooks ---
    discord_webhook_events_url: str = Field(
        default="",
        description="URL del webhook para publicar eventos/combos.",
    )
    discord_webhook_results_url: str = Field(
        default="",
        description="URL del webhook para publicar resultados de carrera.",
    )

    # --- Configuración de la App ---
    app_host: str = Field(default="127.0.0.1")
    app_port: int = Field(default=8000)
    app_debug: bool = Field(default=True)

    # --- Base de Datos ---
    database_url: str = Field(
        default="sqlite+aiosqlite:///./data/ams2_control.db"
    )

    # --- Valores por defecto del servidor ---
    default_server_name: str = Field(default="TEAM NO GRIP MOTORSPORT")

    # --- Rutas derivadas (calculadas, no desde .env) ---
    @property
    def server_cfg_path(self) -> Path:
        return self.ams2_server_config_dir / "server.cfg"

    @property
    def sms_rotate_cfg_path(self) -> Path:
        return self.ams2_server_config_dir / "sms_rotate.cfg"

    @property
    def data_dir(self) -> Path:
        """Directorio de datos internos de la app (SQLite, JSON seed)."""
        return Path("./data")

    @property
    def logs_dir(self) -> Path:
        return Path("./logs")


# Instancia global — importar esta desde cualquier módulo
settings = Settings()
