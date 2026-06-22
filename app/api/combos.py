"""
app/api/combos.py — Router FastAPI para la gestión de combos.
"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.db import crud_combos
from app.db.models import Circuit, CarClass
from sqlalchemy import select
from app.schemas.combo import (
    ComboGenerationFilters,
    ComboResponse,
    ComboCreateRequest,
    ComboUpdateRequest,
    CircuitResponse,
    CarClassResponse
)
from app.core.combo_generator import ComboGenerator

router = APIRouter(prefix="/api/combos", tags=["Combos"])

@router.get("/circuits", response_model=List[CircuitResponse], summary="Obtener circuitos")
async def get_circuits(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Circuit).where(Circuit.is_active == True))
    return list(result.scalars().all())

@router.get("/cars", response_model=List[CarClassResponse], summary="Obtener clases de coches")
async def get_cars(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(CarClass).where(CarClass.is_active == True))
    return list(result.scalars().all())

@router.get("/weather", response_model=List[str], summary="Obtener opciones de clima")
async def get_weather():
    return await ComboGenerator.get_weather_options()

@router.post("/generate", response_model=List[ComboResponse], summary="Generar combos aleatorios")
async def generate_combos(
    filters: ComboGenerationFilters,
    db: AsyncSession = Depends(get_db)
) -> List[ComboResponse]:
    """
    Genera N combos aleatorios en base a los filtros especificados.
    Estos combos NO se guardan en la base de datos automáticamente,
    se devuelven para que el usuario los revise y decida cuáles encolar.
    """
    try:
        combos = await ComboGenerator.generate(db, filters)
        return combos
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/queue", response_model=List[ComboResponse], summary="Ver cola de combos")
async def get_queue(db: AsyncSession = Depends(get_db)) -> List[ComboResponse]:
    """Devuelve la lista de combos que están encolados (status = QUEUED)."""
    combos = await crud_combos.list_queued_combos(db)
    return combos


@router.post("/queue", response_model=ComboResponse, summary="Encolar un combo")
async def enqueue_combo(
    combo_req: ComboCreateRequest,
    db: AsyncSession = Depends(get_db)
) -> ComboResponse:
    """Añade un combo nuevo al final de la cola."""
    # Desempaquetar todos los campos del request excepto car_class_ids
    # (que se pasa por separado como lista de IDs)
    combo_data = combo_req.model_dump(exclude={"car_class_ids"})
    combo = await crud_combos.enqueue_combo(
        db=db,
        car_class_ids=combo_req.car_class_ids,
        **combo_data
    )
    return combo


@router.put("/{combo_id}", response_model=ComboResponse, summary="Editar combo encolado")
async def update_combo(
    combo_id: int,
    updates: ComboUpdateRequest,
    db: AsyncSession = Depends(get_db)
) -> ComboResponse:
    """Modifica un combo que está en la cola."""
    update_data = updates.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No se enviaron campos para actualizar")
        
    combo = await crud_combos.update_combo(db, combo_id, update_data)
    if not combo:
        raise HTTPException(status_code=404, detail="Combo no encontrado o no se puede editar")
    
    return combo


@router.delete("/{combo_id}", summary="Eliminar combo de la cola")
async def delete_combo(
    combo_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Elimina un combo de la cola."""
    success = await crud_combos.delete_combo(db, combo_id)
    if not success:
        raise HTTPException(status_code=404, detail="Combo no encontrado o no está en cola")
    
    return {"success": True, "message": "Combo eliminado de la cola"}
