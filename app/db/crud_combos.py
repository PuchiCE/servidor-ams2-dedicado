"""
app/db/crud_combos.py — Operaciones CRUD para los Combos (Sesiones y Cola).
"""

import logging
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import ComboSession, ComboCar, CarClass

logger = logging.getLogger(__name__)


async def get_combo(db: AsyncSession, combo_id: int) -> Optional[ComboSession]:
    """Obtiene un combo por su ID, pre-cargando sus relaciones clave."""
    query = (
        select(ComboSession)
        .options(
            selectinload(ComboSession.circuit),
            selectinload(ComboSession.combo_cars).selectinload(ComboCar.car_class)
        )
        .where(ComboSession.id == combo_id)
    )
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def list_queued_combos(db: AsyncSession) -> list[ComboSession]:
    """Lista todos los combos en cola, ordenados por posición."""
    query = (
        select(ComboSession)
        .options(
            selectinload(ComboSession.circuit),
            selectinload(ComboSession.combo_cars).selectinload(ComboCar.car_class)
        )
        .where(ComboSession.status == "QUEUED")
        .order_by(ComboSession.queue_position.asc())
    )
    result = await db.execute(query)
    return list(result.scalars().all())


async def enqueue_combo(
    db: AsyncSession, 
    circuit_id: int, 
    car_class_ids: list[int],
    weather: str,
    time_of_day_hour: float,
    time_multiplier: float,
    # Sesiones
    has_practice: bool = True,
    practice_duration: int = 30,
    has_qualify: bool = True,
    qualify_duration: int = 15,
    has_warmup: bool = False,
    warmup_duration: int = 5,
    # Carrera
    race_type: str = "Laps",
    race_duration: int = 10,
    # Reglas
    start_type: str = "Standing",
    formation_lap: bool = False,
    mandatory_pitstop: bool = False,
    # Físicas
    tire_wear: str = "1x",
    fuel_consumption: str = "1x",
    damage_level: str = "Performance",
    # Comunidad
    is_community_proposal: bool = False,
    proposed_by_discord_name: Optional[str] = None
) -> ComboSession:
    """Crea un nuevo combo y lo pone al final de la cola."""
    
    # 1. Determinar posición en la cola
    max_pos_result = await db.execute(
        select(func.max(ComboSession.queue_position))
        .where(ComboSession.status == "QUEUED")
    )
    max_pos = max_pos_result.scalar() or 0
    new_pos = max_pos + 1

    # 2. Obtener coches para validar luces
    cars_query = select(CarClass).where(CarClass.id.in_(car_class_ids))
    cars_result = await db.execute(cars_query)
    cars = list(cars_result.scalars().all())
    
    # Validar luces
    is_night = time_of_day_hour < 6.0 or time_of_day_hour >= 18.0
    warning = "REVISAR LUCES" if (is_night and any(not c.has_headlights for c in cars)) else None

    combo = ComboSession(
        circuit_id=circuit_id,
        weather=weather,
        time_of_day_hour=time_of_day_hour,
        time_multiplier=time_multiplier,
        # Sesiones
        has_practice=has_practice,
        practice_duration=practice_duration,
        has_qualify=has_qualify,
        qualify_duration=qualify_duration,
        has_warmup=has_warmup,
        warmup_duration=warmup_duration,
        # Carrera
        race_type=race_type,
        race_duration=race_duration,
        # Reglas
        start_type=start_type,
        formation_lap=formation_lap,
        mandatory_pitstop=mandatory_pitstop,
        # Físicas
        tire_wear=tire_wear,
        fuel_consumption=fuel_consumption,
        damage_level=damage_level,
        # Estado
        status="QUEUED",
        queue_position=new_pos,
        is_community_proposal=is_community_proposal,
        proposed_by_discord_name=proposed_by_discord_name,
        headlight_warning=warning
    )
    db.add(combo)
    await db.flush() # Para obtener combo.id

    # 3. Vincular coches
    for car_id in car_class_ids:
        combo_car = ComboCar(combo_session_id=combo.id, car_class_id=car_id)
        db.add(combo_car)

    await db.commit()
    logger.info(f"[CRUD] Combo {combo.id} encolado en posición {new_pos}.")
    
    # Recargar con relaciones
    return await get_combo(db, combo.id)


async def update_combo(db: AsyncSession, combo_id: int, updates: dict) -> Optional[ComboSession]:
    """Actualiza campos de un combo. Si cambian los coches, rehace relaciones."""
    combo = await get_combo(db, combo_id)
    if not combo:
        return None

    # Actualizar campos directos
    for k, v in updates.items():
        if hasattr(combo, k) and k != "car_class_ids" and v is not None:
            setattr(combo, k, v)
    
    # Si se actualizan coches
    if "car_class_ids" in updates and updates["car_class_ids"] is not None:
        # Borrar actuales
        for cc in list(combo.combo_cars):
            await db.delete(cc)
        # Crear nuevos
        for cid in updates["car_class_ids"]:
            db.add(ComboCar(combo_session_id=combo.id, car_class_id=cid))
    
    await db.flush()
    
    # Reevaluar warning de luces si se tocó tiempo o coches
    if "time_of_day_hour" in updates or "car_class_ids" in updates:
        combo = await get_combo(db, combo.id) # Recargar relaciones
        is_night = combo.time_of_day_hour < 6.0 or combo.time_of_day_hour >= 18.0
        cars = [cc.car_class for cc in combo.combo_cars]
        combo.headlight_warning = "REVISAR LUCES" if (is_night and any(not c.has_headlights for c in cars)) else None

    await db.commit()
    return await get_combo(db, combo.id)


async def delete_combo(db: AsyncSession, combo_id: int) -> bool:
    """Elimina un combo (solo si está en cola)."""
    combo = await db.get(ComboSession, combo_id)
    if not combo or combo.status != "QUEUED":
        return False
    
    await db.delete(combo)
    await db.commit()
    return True
