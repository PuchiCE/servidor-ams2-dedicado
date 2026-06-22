"""
app/schemas/combo.py — Modelos Pydantic para generación y gestión de Combos.
"""

from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, Field


# ===========================================================
# Filtros para el Generador Aleatorio
# ===========================================================
class ComboGenerationFilters(BaseModel):
    """Parámetros para generar N combos al azar."""
    count: int = Field(default=3, description="Número de combos a generar", ge=1, le=10)
    
    # Filtros de circuitos
    min_year: Optional[int] = Field(default=None, description="Año mínimo del circuito (ej: 1990)")
    max_year: Optional[int] = Field(default=None, description="Año máximo del circuito")
    min_length_km: Optional[float] = Field(default=None, description="Longitud mínima en km")
    max_length_km: Optional[float] = Field(default=None, description="Longitud máxima en km")
    exclude_kart_tracks: bool = Field(default=True, description="Excluir circuitos de karts (grids grandes)")
    exclude_circuit_ids: List[int] = Field(default_factory=list, description="IDs de circuitos que jamás deben salir")

    # Filtros de coches
    allowed_categories: List[str] = Field(default_factory=list, description="Categorías permitidas (vacío = todas)")


# ===========================================================
# Modelos para Lectura (Response)
# ===========================================================
class CarClassResponse(BaseModel):
    id: int
    name: str
    category: Optional[str] = None
    has_headlights: bool

    class Config:
        from_attributes = True

class CircuitResponse(BaseModel):
    id: int
    name: str
    country: Optional[str] = None
    length_km: Optional[float] = None
    year: Optional[int] = None
    is_kart: bool

    class Config:
        from_attributes = True

class ComboResponse(BaseModel):
    """Representa un Combo completo para la UI."""
    id: Optional[int] = None
    circuit: CircuitResponse
    car_classes: List[CarClassResponse]
    
    weather: str
    time_of_day_hour: float
    time_multiplier: float
    
    # Sesiones
    has_practice: bool
    practice_duration: int
    has_qualify: bool
    qualify_duration: int
    has_warmup: bool
    warmup_duration: int
    
    # Carrera
    race_type: str
    race_duration: int
    
    # Reglas
    start_type: str
    formation_lap: bool
    mandatory_pitstop: bool
    
    # Fisicas
    tire_wear: str
    fuel_consumption: str
    damage_level: str
    
    status: str
    queue_position: Optional[int] = None
    is_community_proposal: bool
    proposed_by_discord_name: Optional[str] = None
    headlight_warning: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ===========================================================
# Modelos para Escritura (Request)
# ===========================================================
class ComboCreateRequest(BaseModel):
    """Datos para encolar un nuevo combo manualmente."""
    circuit_id: int
    car_class_ids: List[int] = Field(min_length=1)
    
    weather: str = "Clear"
    time_of_day_hour: float = 14.0
    time_multiplier: float = 1.0
    
    has_practice: bool = True
    practice_duration: int = 30
    has_qualify: bool = True
    qualify_duration: int = 15
    has_warmup: bool = False
    warmup_duration: int = 5
    
    race_type: str = "Laps"
    race_duration: int = 10
    
    start_type: str = "Standing"
    formation_lap: bool = False
    mandatory_pitstop: bool = False
    
    tire_wear: str = "1x"
    fuel_consumption: str = "1x"
    damage_level: str = "Performance"
    
    is_community_proposal: bool = False
    proposed_by_discord_name: Optional[str] = None

class ComboUpdateRequest(BaseModel):
    """Edición de un combo antes de correr."""
    circuit_id: Optional[int] = None
    car_class_ids: Optional[List[int]] = None
    weather: Optional[str] = None
    time_of_day_hour: Optional[float] = None
    time_multiplier: Optional[float] = None
    has_practice: Optional[bool] = None
    practice_duration: Optional[int] = None
    has_qualify: Optional[bool] = None
    qualify_duration: Optional[int] = None
    has_warmup: Optional[bool] = None
    warmup_duration: Optional[int] = None
    race_type: Optional[str] = None
    race_duration: Optional[int] = None
    start_type: Optional[str] = None
    formation_lap: Optional[bool] = None
    mandatory_pitstop: Optional[bool] = None
    tire_wear: Optional[str] = None
    fuel_consumption: Optional[str] = None
    damage_level: Optional[str] = None
