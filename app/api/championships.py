"""
app/api/championships.py — Router FastAPI para la gestión de campeonatos.
"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.db import crud_championships
from app.schemas.championship import (
    ChampionshipCreate,
    ChampionshipUpdate,
    ChampionshipRoundCreate,
    ChampionshipResponse,
    ChampionshipRoundResponse,
    ChampionshipStanding,
)

router = APIRouter(prefix="/api/championships", tags=["Campeonatos"])


@router.post("/", response_model=ChampionshipResponse, summary="Crear campeonato")
async def create_championship(
    payload: ChampionshipCreate,
    db: AsyncSession = Depends(get_db),
) -> ChampionshipResponse:
    """Crea un campeonato nuevo en estado DRAFT."""
    champ = await crud_championships.create_championship(db, payload.name)
    return champ


@router.get("/", response_model=List[ChampionshipResponse], summary="Listar campeonatos")
async def list_championships(
    db: AsyncSession = Depends(get_db),
) -> List[ChampionshipResponse]:
    """Devuelve todos los campeonatos con sus rondas."""
    return await crud_championships.list_championships(db)


@router.get("/{champ_id}", response_model=ChampionshipResponse, summary="Detalle de campeonato")
async def get_championship(
    champ_id: int,
    db: AsyncSession = Depends(get_db),
) -> ChampionshipResponse:
    """Devuelve un campeonato con sus rondas y combos asociados."""
    champ = await crud_championships.get_championship(db, champ_id)
    if not champ:
        raise HTTPException(status_code=404, detail="Campeonato no encontrado")
    return champ


@router.put("/{champ_id}", response_model=ChampionshipResponse, summary="Actualizar campeonato")
async def update_championship(
    champ_id: int,
    payload: ChampionshipUpdate,
    db: AsyncSession = Depends(get_db),
) -> ChampionshipResponse:
    """Modifica nombre y/o estado de un campeonato."""
    update_data = payload.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No se enviaron campos para actualizar")

    champ = await crud_championships.update_championship(db, champ_id, update_data)
    if not champ:
        raise HTTPException(status_code=404, detail="Campeonato no encontrado")
    return champ


@router.delete("/{champ_id}", summary="Eliminar campeonato")
async def delete_championship(
    champ_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Elimina un campeonato. Solo se permite si está en estado DRAFT."""
    success = await crud_championships.delete_championship(db, champ_id)
    if not success:
        raise HTTPException(
            status_code=400,
            detail="Campeonato no encontrado o no está en estado DRAFT",
        )
    return {"success": True, "message": "Campeonato eliminado"}


@router.post(
    "/{champ_id}/rounds",
    response_model=ChampionshipRoundResponse,
    summary="Añadir ronda",
)
async def add_round(
    champ_id: int,
    payload: ChampionshipRoundCreate,
    db: AsyncSession = Depends(get_db),
) -> ChampionshipRoundResponse:
    """Añade una ronda al campeonato, vinculándola a un combo existente."""
    # Verificar que el campeonato existe
    champ = await crud_championships.get_championship(db, champ_id)
    if not champ:
        raise HTTPException(status_code=404, detail="Campeonato no encontrado")

    rnd = await crud_championships.add_round(
        db, champ_id, payload.combo_session_id, payload.round_number
    )
    return rnd


@router.delete(
    "/{champ_id}/rounds/{round_id}",
    summary="Eliminar ronda",
)
async def remove_round(
    champ_id: int,
    round_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Elimina una ronda del campeonato."""
    success = await crud_championships.remove_round(db, round_id)
    if not success:
        raise HTTPException(status_code=404, detail="Ronda no encontrada")
    return {"success": True, "message": "Ronda eliminada"}


@router.get(
    "/{champ_id}/standings",
    response_model=List[ChampionshipStanding],
    summary="Clasificación del campeonato",
)
async def get_standings(
    champ_id: int,
    db: AsyncSession = Depends(get_db),
) -> List[ChampionshipStanding]:
    """
    Devuelve la clasificación del campeonato basada en el sistema de puntos
    dinámico por participación (1.º = N puntos, siendo N el nº de pilotos).
    """
    # Verificar que el campeonato existe
    champ = await crud_championships.get_championship(db, champ_id)
    if not champ:
        raise HTTPException(status_code=404, detail="Campeonato no encontrado")

    standings = await crud_championships.get_standings(db, champ_id)
    return standings
