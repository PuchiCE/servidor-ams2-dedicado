"""
app/schemas/championship.py — Modelos Pydantic para Campeonatos.
"""

from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, field_validator

from app.schemas.combo import ComboResponse


# ===========================================================
# Modelos para Escritura (Request)
# ===========================================================

class ChampionshipCreate(BaseModel):
    """Datos para crear un campeonato nuevo."""
    name: str


class ChampionshipUpdate(BaseModel):
    """Datos opcionales para editar un campeonato."""
    name: Optional[str] = None
    status: Optional[str] = None

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: Optional[str]) -> Optional[str]:
        """Solo se permiten los estados DRAFT, ACTIVE y FINISHED."""
        if v is not None and v not in ("DRAFT", "ACTIVE", "FINISHED"):
            raise ValueError("El estado debe ser DRAFT, ACTIVE o FINISHED")
        return v


class ChampionshipRoundCreate(BaseModel):
    """Datos para añadir una ronda a un campeonato."""
    combo_session_id: int
    round_number: int


# ===========================================================
# Modelos para Lectura (Response)
# ===========================================================

class ChampionshipRoundResponse(BaseModel):
    """Representa una ronda de campeonato para la UI."""
    id: int
    championship_id: int
    combo_session_id: int
    round_number: int
    is_completed: bool
    combo_session: Optional[ComboResponse] = None

    class Config:
        from_attributes = True


class ChampionshipResponse(BaseModel):
    """Representa un campeonato completo para la UI."""
    id: int
    name: str
    status: str
    created_at: Optional[datetime] = None
    rounds: List[ChampionshipRoundResponse] = []

    class Config:
        from_attributes = True


class ChampionshipStanding(BaseModel):
    """Posición de un piloto en la clasificación del campeonato."""
    driver_name: str
    driver_id: int
    total_points: int
    rounds_participated: int
