"""
tests/test_config_parser.py — Tests unitarios para el parser de configuración.

Ejecutar con: python -m pytest tests/ -v
"""

import asyncio
import tempfile
from pathlib import Path

import pytest

from app.core.config_parser import AMS2ConfigParser


# ===========================================================
# Contenido de ejemplo de un server.cfg real de AMS2
# ===========================================================

SAMPLE_SERVER_CFG = """# Automobilista 2 Dedicated Server Configuration
# Generado automáticamente — NO editar manualmente

SERVER_NAME=TEAM NO GRIP MOTORSPORT
PASSWORD=
ADMIN_PASSWORD=admin123
MAX_PLAYERS=32
TRACK=sebring
VEHICLE_CLASS=GT3
DAMAGE=2
FUEL_USAGE=1
TYRE_WEAR=1
ALLOWED_VIEWS=255
GRID_SIZE=32
"""

SAMPLE_ROTATE_CFG = """# sms_rotate.cfg — Rotación de pistas
ROTATE_TRACK_0=sebring
ROTATE_VEHICLE_0=GT3
ROTATE_TIME_0=12.0
ROTATE_WEATHER_0=Clear
"""


@pytest.fixture
def tmp_server_cfg(tmp_path: Path) -> Path:
    """Crea un server.cfg de prueba en un directorio temporal."""
    cfg_file = tmp_path / "server.cfg"
    cfg_file.write_text(SAMPLE_SERVER_CFG, encoding="utf-8")
    return cfg_file


@pytest.fixture
def tmp_rotate_cfg(tmp_path: Path) -> Path:
    cfg_file = tmp_path / "sms_rotate.cfg"
    cfg_file.write_text(SAMPLE_ROTATE_CFG, encoding="utf-8")
    return cfg_file


# ===========================================================
# Tests
# ===========================================================

class TestAMS2ConfigParser:

    def test_load_and_get(self, tmp_server_cfg: Path):
        """Verifica que se leen correctamente las claves del archivo."""
        parser = AMS2ConfigParser(tmp_server_cfg)
        asyncio.run(parser.load())

        assert parser.get("SERVER_NAME") == "TEAM NO GRIP MOTORSPORT"
        assert parser.get("PASSWORD") == ""
        assert parser.get("MAX_PLAYERS") == "32"
        assert parser.get("CLAVE_INEXISTENTE") is None
        assert parser.get("CLAVE_INEXISTENTE", default="fallback") == "fallback"

    def test_get_int(self, tmp_server_cfg: Path):
        parser = AMS2ConfigParser(tmp_server_cfg)
        asyncio.run(parser.load())

        assert parser.get_int("MAX_PLAYERS") == 32
        assert parser.get_int("CLAVE_INEXISTENTE", default=99) == 99

    def test_get_bool(self, tmp_server_cfg: Path):
        parser = AMS2ConfigParser(tmp_server_cfg)
        asyncio.run(parser.load())

        # DAMAGE=2 no es un bool estándar, debe devolver False
        assert parser.get_bool("DAMAGE") == False  # noqa: E712

    def test_set_existing_key(self, tmp_server_cfg: Path):
        """Modificar una clave existente."""
        parser = AMS2ConfigParser(tmp_server_cfg)
        asyncio.run(parser.load())

        parser.set("SERVER_NAME", "NUEVO NOMBRE")
        assert parser.get("SERVER_NAME") == "NUEVO NOMBRE"

    def test_set_new_key(self, tmp_server_cfg: Path):
        """Añadir una clave que no existía."""
        parser = AMS2ConfigParser(tmp_server_cfg)
        asyncio.run(parser.load())

        parser.set("NUEVA_CLAVE", "valor_nuevo")
        assert parser.get("NUEVA_CLAVE") == "valor_nuevo"

    def test_save_preserves_comments(self, tmp_server_cfg: Path):
        """El guardado debe preservar los comentarios del archivo original."""
        parser = AMS2ConfigParser(tmp_server_cfg)
        asyncio.run(parser.load())

        parser.set("MAX_PLAYERS", "24")
        asyncio.run(parser.save())

        # Releer el archivo
        content = tmp_server_cfg.read_text(encoding="utf-8")
        assert "# Automobilista 2 Dedicated Server Configuration" in content
        assert "MAX_PLAYERS=24" in content
        assert "SERVER_NAME=TEAM NO GRIP MOTORSPORT" in content

    def test_save_creates_backup(self, tmp_server_cfg: Path):
        """El guardado debe crear un archivo .cfg.bak."""
        parser = AMS2ConfigParser(tmp_server_cfg)
        asyncio.run(parser.load())
        parser.set("PASSWORD", "test123")
        asyncio.run(parser.save())

        backup = tmp_server_cfg.with_suffix(".cfg.bak")
        assert backup.exists(), "No se creó el archivo de backup .cfg.bak"

    def test_get_all(self, tmp_server_cfg: Path):
        """get_all() debe devolver todas las claves como dict."""
        parser = AMS2ConfigParser(tmp_server_cfg)
        asyncio.run(parser.load())

        all_config = parser.get_all()
        assert isinstance(all_config, dict)
        assert "SERVER_NAME" in all_config
        assert "MAX_PLAYERS" in all_config
        # Los comentarios NO deben aparecer
        assert not any(k.startswith("#") for k in all_config)

    def test_nonexistent_file(self, tmp_path: Path):
        """No debe lanzar excepción si el archivo no existe."""
        parser = AMS2ConfigParser(tmp_path / "nonexistent.cfg")
        # No debe lanzar excepción
        asyncio.run(parser.load())
        assert parser.get_all() == {}

    def test_update_multiple_keys(self, tmp_server_cfg: Path):
        """update() debe aplicar múltiples cambios a la vez."""
        parser = AMS2ConfigParser(tmp_server_cfg)
        asyncio.run(parser.load())

        parser.update({
            "SERVER_NAME": "TEST SERVER",
            "MAX_PLAYERS": "16",
            "PASSWORD": "secreto",
        })

        assert parser.get("SERVER_NAME") == "TEST SERVER"
        assert parser.get("MAX_PLAYERS") == "16"
        assert parser.get("PASSWORD") == "secreto"


if __name__ == "__main__":
    # Ejecución directa: python tests/test_config_parser.py
    import sys
    sys.exit(pytest.main([__file__, "-v"]))
