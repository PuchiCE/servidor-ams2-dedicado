"""
app/core/config_parser.py — Parser para los archivos de configuración de AMS2.

Maneja la lectura y escritura de archivos de texto estructurados en formato
clave-valor (similar a INI) que usa AMS2:

  - server.cfg: Nombre del servidor, contraseñas, puertos, etc.
  - sms_rotate.cfg: Rotación de pistas y configuración de sesiones.

Formato de los archivos:
  # Esto es un comentario
  CLAVE=valor
  OTRA_CLAVE=otro valor con espacios
  FLAG_SIN_VALOR=
"""

import re
import aiofiles
from pathlib import Path
from typing import Any, Optional
import logging

logger = logging.getLogger(__name__)


class AMS2ConfigParser:
    """
    Parser para los archivos de configuración clave-valor de AMS2.

    Preserva los comentarios y el orden de las líneas al guardar,
    solo modificando los valores de las claves especificadas.
    """

    # Patrón: captura CLAVE y VALOR (valor puede ser vacío)
    # Soporta espacios alrededor del signo =
    _KEY_VALUE_RE = re.compile(r"^([A-Za-z0-9_]+)\s*=\s*(.*)$")
    _COMMENT_RE = re.compile(r"^\s*#")
    _BLANK_RE = re.compile(r"^\s*$")

    def __init__(self, file_path: Path) -> None:
        self.file_path = file_path
        # Lista interna que preserva el orden y los comentarios:
        # Cada elemento es un dict con 'type' y 'content'/'key'/'value'
        self._lines: list[dict] = []
        # Índice rápido: clave -> índice en self._lines
        self._index: dict[str, int] = {}

    # ----------------------------------------------------------
    # Lectura
    # ----------------------------------------------------------

    async def load(self) -> None:
        """
        Carga y parsea el archivo de configuración desde disco.
        Si el archivo no existe, lo reporta pero no lanza excepción.
        """
        self._lines = []
        self._index = {}

        if not self.file_path.exists():
            logger.warning(f"[ConfigParser] Archivo no encontrado: {self.file_path}")
            return

        async with aiofiles.open(self.file_path, "r", encoding="utf-8", errors="replace") as f:
            raw_content = await f.read()

        for raw_line in raw_content.splitlines():
            self._parse_line(raw_line)

        logger.info(f"[ConfigParser] Cargado: {self.file_path} ({len(self._lines)} líneas, {len(self._index)} claves)")

    def _parse_line(self, raw_line: str) -> None:
        """Clasifica y almacena una línea en la estructura interna."""
        if self._COMMENT_RE.match(raw_line):
            self._lines.append({"type": "comment", "content": raw_line})
        elif self._BLANK_RE.match(raw_line):
            self._lines.append({"type": "blank", "content": raw_line})
        else:
            m = self._KEY_VALUE_RE.match(raw_line)
            if m:
                key = m.group(1).strip()
                value = m.group(2).strip()
                entry = {"type": "kv", "key": key, "value": value, "raw": raw_line}
                idx = len(self._lines)
                self._lines.append(entry)
                self._index[key] = idx
            else:
                # Línea no reconocida: la preservamos tal cual
                self._lines.append({"type": "unknown", "content": raw_line})

    # ----------------------------------------------------------
    # Acceso a valores
    # ----------------------------------------------------------

    def get(self, key: str, default: Any = None) -> Optional[str]:
        """Devuelve el valor de la clave, o `default` si no existe."""
        idx = self._index.get(key)
        if idx is None:
            return default
        return self._lines[idx]["value"]

    def get_int(self, key: str, default: int = 0) -> int:
        """Devuelve el valor como entero."""
        val = self.get(key)
        if val is None:
            return default
        try:
            return int(val)
        except ValueError:
            return default

    def get_bool(self, key: str, default: bool = False) -> bool:
        """Devuelve el valor como booleano (1/true/yes = True)."""
        val = self.get(key, "").lower()
        return val in ("1", "true", "yes", "on")

    def get_all(self) -> dict[str, str]:
        """Devuelve todas las claves y valores como diccionario."""
        return {
            entry["key"]: entry["value"]
            for entry in self._lines
            if entry["type"] == "kv"
        }

    # ----------------------------------------------------------
    # Modificación de valores
    # ----------------------------------------------------------

    def set(self, key: str, value: Any) -> None:
        """
        Establece el valor de una clave existente.
        Si la clave no existe, la añade al final del archivo.
        El valor se convierte a string automáticamente.
        """
        str_value = str(value)

        if key in self._index:
            idx = self._index[key]
            self._lines[idx]["value"] = str_value
            self._lines[idx]["raw"] = f"{key}={str_value}"
        else:
            # Clave nueva: añadir al final
            entry = {"type": "kv", "key": key, "value": str_value, "raw": f"{key}={str_value}"}
            self._index[key] = len(self._lines)
            self._lines.append(entry)
            logger.debug(f"[ConfigParser] Nueva clave añadida: {key}={str_value!r}")

    def update(self, updates: dict[str, Any]) -> None:
        """Actualiza múltiples claves de una vez."""
        for key, value in updates.items():
            self.set(key, value)

    # ----------------------------------------------------------
    # Escritura
    # ----------------------------------------------------------

    async def save(self) -> None:
        """
        Escribe el archivo de configuración de vuelta a disco.
        Preserva comentarios, líneas en blanco y el orden original.
        Crea una copia de seguridad (.bak) antes de sobreescribir.
        """
        if not self._lines:
            logger.warning("[ConfigParser] Intento de guardar archivo vacío. Abortado.")
            return

        # Crear backup
        backup_path = self.file_path.with_suffix(".cfg.bak")
        if self.file_path.exists():
            try:
                import shutil
                shutil.copy2(self.file_path, backup_path)
                logger.debug(f"[ConfigParser] Backup creado: {backup_path}")
            except Exception as e:
                logger.warning(f"[ConfigParser] No se pudo crear backup: {e}")

        # Reconstruir el contenido del archivo
        output_lines = []
        for entry in self._lines:
            if entry["type"] == "kv":
                output_lines.append(f"{entry['key']}={entry['value']}")
            else:
                output_lines.append(entry["content"])

        content = "\n".join(output_lines) + "\n"

        async with aiofiles.open(self.file_path, "w", encoding="utf-8") as f:
            await f.write(content)

        logger.info(f"[ConfigParser] Guardado: {self.file_path}")

    # ----------------------------------------------------------
    # Utilidades
    # ----------------------------------------------------------

    def __repr__(self) -> str:
        return f"<AMS2ConfigParser file={self.file_path.name!r} keys={len(self._index)}>"


# ===========================================================
# Funciones de alto nivel para los archivos específicos de AMS2
# ===========================================================

async def load_server_cfg(config_dir: Path) -> AMS2ConfigParser:
    """Carga y devuelve el parser de server.cfg."""
    parser = AMS2ConfigParser(config_dir / "server.cfg")
    await parser.load()
    return parser


async def load_rotate_cfg(config_dir: Path) -> AMS2ConfigParser:
    """Carga y devuelve el parser de sms_rotate.cfg."""
    parser = AMS2ConfigParser(config_dir / "sms_rotate.cfg")
    await parser.load()
    return parser


async def get_server_config_dict(config_dir: Path) -> dict[str, str]:
    """
    Devuelve un diccionario con todos los valores de server.cfg.
    Útil para mostrar la configuración en la UI.
    """
    parser = await load_server_cfg(config_dir)
    return parser.get_all()


async def update_server_cfg(config_dir: Path, updates: dict[str, Any]) -> dict:
    """
    Aplica un conjunto de cambios a server.cfg y guarda el archivo.

    Devuelve un diccionario con el resultado de la operación.
    """
    parser = await load_server_cfg(config_dir)
    parser.update(updates)
    await parser.save()

    return {
        "success": True,
        "updated_keys": list(updates.keys()),
        "file": str(parser.file_path),
    }


async def update_rotate_cfg(config_dir: Path, updates: dict[str, Any]) -> dict:
    """
    Aplica cambios a sms_rotate.cfg y guarda el archivo.
    """
    parser = await load_rotate_cfg(config_dir)
    parser.update(updates)
    await parser.save()

    return {
        "success": True,
        "updated_keys": list(updates.keys()),
        "file": str(parser.file_path),
    }
