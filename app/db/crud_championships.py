"""
app/db/crud_championships.py — Operaciones CRUD para Campeonatos.
"""

import logging
from collections import defaultdict
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import (
    Championship, ChampionshipRound,
    ComboSession, ComboCar, SessionResult, Driver,
)

logger = logging.getLogger(__name__)


# ---- Opciones de carga eager reutilizables ----
def _championship_load_options():
    """Devuelve las opciones de carga eager para un Championship completo."""
    return [
        selectinload(Championship.rounds)
        .selectinload(ChampionshipRound.combo_session)
        .selectinload(ComboSession.circuit),
        selectinload(Championship.rounds)
        .selectinload(ChampionshipRound.combo_session)
        .selectinload(ComboSession.combo_cars)
        .selectinload(ComboCar.car_class),
    ]


async def create_championship(db: AsyncSession, name: str) -> Championship:
    """Crea un campeonato nuevo en estado DRAFT."""
    champ = Championship(name=name)
    db.add(champ)
    await db.flush()
    logger.info(f"[CRUD] Campeonato {champ.id} creado: {name!r}")
    return champ


async def list_championships(db: AsyncSession) -> list[Championship]:
    """Lista todos los campeonatos, pre-cargando rondas y sus combos."""
    query = (
        select(Championship)
        .options(*_championship_load_options())
        .order_by(Championship.created_at.desc())
    )
    result = await db.execute(query)
    return list(result.scalars().unique().all())


async def get_championship(db: AsyncSession, champ_id: int) -> Optional[Championship]:
    """Obtiene un campeonato por su ID, pre-cargando relaciones clave."""
    query = (
        select(Championship)
        .options(*_championship_load_options())
        .where(Championship.id == champ_id)
    )
    result = await db.execute(query)
    return result.scalar_one_or_none()


async def update_championship(
    db: AsyncSession, champ_id: int, updates: dict
) -> Optional[Championship]:
    """Actualiza campos de un campeonato existente."""
    champ = await get_championship(db, champ_id)
    if not champ:
        return None

    for k, v in updates.items():
        if hasattr(champ, k) and v is not None:
            setattr(champ, k, v)

    await db.flush()
    logger.info(f"[CRUD] Campeonato {champ_id} actualizado: {updates}")
    return await get_championship(db, champ_id)


async def delete_championship(db: AsyncSession, champ_id: int) -> bool:
    """Elimina un campeonato (solo si está en estado DRAFT)."""
    champ = await db.get(Championship, champ_id)
    if not champ or champ.status != "DRAFT":
        return False

    await db.delete(champ)
    await db.flush()
    logger.info(f"[CRUD] Campeonato {champ_id} eliminado.")
    return True


async def add_round(
    db: AsyncSession,
    champ_id: int,
    combo_session_id: int,
    round_number: int,
) -> ChampionshipRound:
    """Añade una ronda a un campeonato, vinculándola a un combo existente."""
    rnd = ChampionshipRound(
        championship_id=champ_id,
        combo_session_id=combo_session_id,
        round_number=round_number,
    )
    db.add(rnd)
    await db.flush()
    logger.info(
        f"[CRUD] Ronda {rnd.id} añadida al campeonato {champ_id} "
        f"(combo={combo_session_id}, nº={round_number})"
    )
    return rnd


async def remove_round(db: AsyncSession, round_id: int) -> bool:
    """Elimina una ronda de un campeonato."""
    rnd = await db.get(ChampionshipRound, round_id)
    if not rnd:
        return False

    await db.delete(rnd)
    await db.flush()
    logger.info(f"[CRUD] Ronda {round_id} eliminada.")
    return True


async def get_standings(db: AsyncSession, champ_id: int) -> list[dict]:
    """
    Calcula la clasificación de un campeonato basándose en los resultados
    de carrera de las rondas.

    Sistema de puntos dinámico por participación:
      - El 1.º recibe N puntos (N = nº de pilotos que iniciaron la carrera).
      - El 2.º recibe N-1, el 3.º N-2, etc.
    """
    # 1. Obtener los combo_session_ids del campeonato
    rounds_query = (
        select(ChampionshipRound.combo_session_id)
        .where(ChampionshipRound.championship_id == champ_id)
    )
    rounds_result = await db.execute(rounds_query)
    combo_ids = [row[0] for row in rounds_result.all()]

    if not combo_ids:
        return []

    # 2. Obtener resultados de carrera de esas sesiones
    results_query = (
        select(SessionResult)
        .options(selectinload(SessionResult.driver))
        .where(SessionResult.combo_session_id.in_(combo_ids))
        .order_by(SessionResult.combo_session_id, SessionResult.finish_position)
    )
    results_result = await db.execute(results_query)
    results = list(results_result.scalars().all())

    if not results:
        return []

    # 3. Agrupar por sesión para contar pilotos que iniciaron
    session_results: dict[int, list[SessionResult]] = defaultdict(list)
    for r in results:
        session_results[r.combo_session_id].append(r)

    # 4. Calcular puntos por piloto
    driver_points: dict[int, dict] = {}
    for combo_id, session_res in session_results.items():
        total_starters = len(session_res)
        for sr in session_res:
            # Puntos = N - posición + 1  (1º = N, 2º = N-1, ...)
            points = max(total_starters - sr.finish_position + 1, 0)

            if sr.driver_id not in driver_points:
                driver_points[sr.driver_id] = {
                    "driver_id": sr.driver_id,
                    "driver_name": sr.driver.steam_name if sr.driver else f"Driver {sr.driver_id}",
                    "total_points": 0,
                    "rounds_participated": 0,
                }
            driver_points[sr.driver_id]["total_points"] += points
            driver_points[sr.driver_id]["rounds_participated"] += 1

    # 5. Ordenar por puntos totales (desc) y devolver
    standings = sorted(
        driver_points.values(),
        key=lambda d: d["total_points"],
        reverse=True,
    )
    return standings
