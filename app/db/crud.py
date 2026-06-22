"""
app/db/crud.py — Operaciones CRUD de acceso a datos.

Funciones asíncronas que encapsulan las queries SQLAlchemy.
Los routers de la API llaman a estas funciones, no a SQLAlchemy directamente.
"""

import logging
from datetime import datetime
from typing import Optional

from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    AppSetting,
    Driver,
    BannedDriver,
    ServerLog,
    ComboSession,
    ComboCar,
    Circuit,
    CarClass
)

logger = logging.getLogger(__name__)


# ===========================================================
# AppSettings — Configuración KV desde la UI
# ===========================================================

async def get_setting(db: AsyncSession, key: str) -> Optional[str]:
    """Obtiene el valor de una clave de configuración."""
    result = await db.execute(select(AppSetting).where(AppSetting.key == key))
    setting = result.scalar_one_or_none()
    return setting.value if setting else None


async def set_setting(db: AsyncSession, key: str, value: str, description: str = "") -> AppSetting:
    """Crea o actualiza una clave de configuración."""
    result = await db.execute(select(AppSetting).where(AppSetting.key == key))
    setting = result.scalar_one_or_none()

    if setting:
        setting.value = value
        if description:
            setting.description = description
    else:
        setting = AppSetting(key=key, value=value, description=description)
        db.add(setting)

    await db.flush()
    return setting


async def get_all_settings(db: AsyncSession) -> dict[str, str]:
    """Devuelve todas las claves de configuración como dict."""
    result = await db.execute(select(AppSetting))
    settings = result.scalars().all()
    return {s.key: s.value for s in settings if s.value is not None}


# ===========================================================
# Drivers — Pilotos
# ===========================================================

async def get_or_create_driver(
    db: AsyncSession,
    steam_id: str,
    steam_name: str,
) -> tuple[Driver, bool]:
    """
    Busca un piloto por steam_id. Si no existe, lo crea.
    Devuelve (driver, created: bool).
    """
    result = await db.execute(select(Driver).where(Driver.steam_id == steam_id))
    driver = result.scalar_one_or_none()

    if driver:
        # Actualizar nombre si cambió
        if driver.steam_name != steam_name:
            driver.steam_name = steam_name
        driver.last_seen_at = datetime.now()
        await db.flush()
        return driver, False

    driver = Driver(steam_id=steam_id, steam_name=steam_name)
    db.add(driver)
    await db.flush()
    logger.info(f"[CRUD] Nuevo piloto registrado: {steam_name} ({steam_id})")
    return driver, True


async def get_driver_by_steam_id(db: AsyncSession, steam_id: str) -> Optional[Driver]:
    result = await db.execute(select(Driver).where(Driver.steam_id == steam_id))
    return result.scalar_one_or_none()


async def get_all_drivers(
    db: AsyncSession,
    include_banned: bool = True,
    limit: int = 100,
    offset: int = 0,
) -> list[Driver]:
    query = select(Driver)
    if not include_banned:
        query = query.where(Driver.is_banned == False)  # noqa: E712
    query = query.order_by(Driver.steam_name).limit(limit).offset(offset)
    result = await db.execute(query)
    return list(result.scalars().all())


# ===========================================================
# BannedDrivers — Lista Negra
# ===========================================================

async def ban_driver(
    db: AsyncSession,
    driver_id: int,
    reason: str,
    banned_by: str,
    is_permanent: bool = True,
    expires_at: Optional[datetime] = None,
) -> BannedDriver:
    """Registra un ban y marca al piloto como baneado."""
    # Actualizar el flag rápido en el driver
    driver = await db.get(Driver, driver_id)
    if driver:
        driver.is_banned = True

    ban = BannedDriver(
        driver_id=driver_id,
        reason=reason,
        banned_by=banned_by,
        is_permanent=is_permanent,
        expires_at=expires_at,
    )
    db.add(ban)
    await db.flush()

    logger.info(f"[CRUD] Piloto {driver_id} baneado por {banned_by}. Motivo: {reason}")
    return ban


async def unban_driver(db: AsyncSession, driver_id: int) -> bool:
    """Elimina el ban activo de un piloto."""
    driver = await db.get(Driver, driver_id)
    if not driver:
        return False

    driver.is_banned = False

    # Marcar todos los bans activos como expirados
    result = await db.execute(
        select(BannedDriver).where(
            BannedDriver.driver_id == driver_id,
            BannedDriver.is_permanent == True,  # noqa: E712
        )
    )
    for ban in result.scalars().all():
        ban.is_permanent = False
        ban.expires_at = datetime.now()

    await db.flush()
    logger.info(f"[CRUD] Piloto {driver_id} desbaneado.")
    return True


async def get_ban_list(db: AsyncSession) -> list[BannedDriver]:
    """Devuelve la lista de bans activos."""
    query = (
        select(BannedDriver)
        .where(BannedDriver.is_permanent == True)  # noqa: E712
        .order_by(desc(BannedDriver.banned_at))
    )
    result = await db.execute(query)
    return list(result.scalars().all())


# ===========================================================
# ServerLogs — Log interno de eventos
# ===========================================================

async def add_server_log(
    db: AsyncSession,
    source: str,
    message: str,
    log_level: str = "INFO",
) -> ServerLog:
    """Registra un evento interno en la tabla server_logs."""
    log = ServerLog(source=source, message=message, log_level=log_level)
    db.add(log)
    await db.flush()
    return log


async def get_server_logs(
    db: AsyncSession,
    source: Optional[str] = None,
    log_level: Optional[str] = None,
    limit: int = 100,
) -> list[ServerLog]:
    """Obtiene los logs internos con filtros opcionales."""
    query = select(ServerLog).order_by(desc(ServerLog.timestamp)).limit(limit)
    if source:
        query = query.where(ServerLog.source == source)
    if log_level:
        query = query.where(ServerLog.log_level == log_level)

    result = await db.execute(query)
    return list(result.scalars().all())
