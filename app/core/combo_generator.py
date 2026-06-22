"""
app/core/combo_generator.py — Motor de generación aleatoria de combos.

Aplica filtros, selecciona aleatoriamente de la base de datos,
y valida las reglas de negocio (ej. "REVISAR LUCES").
"""

import random
import json
import logging
from typing import List
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Circuit, CarClass, ComboSession, ComboCar
from app.schemas.combo import ComboGenerationFilters, ComboResponse, CircuitResponse, CarClassResponse
from config import settings

logger = logging.getLogger(__name__)


class ComboGenerator:
    """Clase principal para la lógica de generación y validación de combos."""

    @staticmethod
    async def get_weather_options() -> List[str]:
        """Obtiene las opciones de clima desde el seed file."""
        weather_path = settings.data_dir / "weather.json"
        if weather_path.exists():
            return json.loads(weather_path.read_text(encoding="utf-8"))
        return ["Clear", "Light Cloud", "Overcast", "Rain", "Random"]

    @staticmethod
    def _check_headlight_warning(time_of_day: float, cars: List[CarClass]) -> str | None:
        """
        REGLA DE NEGOCIO: Si es de noche y algún coche no tiene faros, advertir.
        Nocturno: antes de las 6:00 o después (incluido) de las 18:00.
        """
        is_night = time_of_day < 6.0 or time_of_day >= 18.0
        if is_night:
            for car in cars:
                if not car.has_headlights:
                    return "REVISAR LUCES"
        return None

    @classmethod
    async def generate(
        cls, db: AsyncSession, filters: ComboGenerationFilters
    ) -> List[ComboResponse]:
        """
        Genera N combos aleatorios en memoria sin guardarlos en BD aún.
        (Se devuelven a la UI para que el admin los revise y decida encolarlos).
        """
        
        # 1. Filtrar Circuitos
        circuit_query = select(Circuit).where(Circuit.is_active == True)
        
        if filters.exclude_kart_tracks:
            circuit_query = circuit_query.where(Circuit.is_kart == False)
        if filters.min_year is not None:
            circuit_query = circuit_query.where(Circuit.year >= filters.min_year)
        if filters.max_year is not None:
            circuit_query = circuit_query.where(Circuit.year <= filters.max_year)
        if filters.min_length_km is not None:
            circuit_query = circuit_query.where(Circuit.length_km >= filters.min_length_km)
        if filters.max_length_km is not None:
            circuit_query = circuit_query.where(Circuit.length_km <= filters.max_length_km)
        if filters.exclude_circuit_ids:
            circuit_query = circuit_query.where(Circuit.id.notin_(filters.exclude_circuit_ids))

        circuits_result = await db.execute(circuit_query)
        available_circuits = list(circuits_result.scalars().all())

        if not available_circuits:
            raise ValueError("No hay circuitos que cumplan con los filtros especificados.")

        # 2. Filtrar Coches
        car_query = select(CarClass).where(CarClass.is_active == True)
        if filters.allowed_categories:
            car_query = car_query.where(CarClass.category.in_(filters.allowed_categories))

        cars_result = await db.execute(car_query)
        available_cars = list(cars_result.scalars().all())

        if not available_cars:
            raise ValueError("No hay coches que cumplan con los filtros especificados.")

        # 3. Opciones de Clima
        weathers = await cls.get_weather_options()

        # 4. Generar N combos
        generated = []
        for _ in range(filters.count):
            circuit = random.choice(available_circuits)
            # Por defecto escogemos 1 clase aleatoria, aunque el sistema soporta multiclase
            selected_cars = [random.choice(available_cars)]
            
            weather = random.choice(weathers)
            
            # Hora aleatoria (0.0 a 23.5 en incrementos de 0.5)
            time_of_day = random.choice([x / 2.0 for x in range(0, 48)])
            
            # Multiplicador de tiempo (1x, 2x, 5x, 10x)
            time_multiplier = random.choice([1.0, 2.0, 5.0, 10.0])

            # Sesiones
            has_practice = random.random() < 0.7
            practice_duration = random.choice([15, 20, 30, 45])
            has_qualify = random.random() < 0.8
            qualify_duration = random.choice([10, 15, 20])
            has_warmup = random.random() < 0.2
            warmup_duration = 5
            
            # Carrera
            race_type = "Laps" if random.random() < 0.8 else "Minutes"
            race_duration = random.randint(5, 25) if race_type == "Laps" else random.choice([15, 20, 30, 45, 60])
            
            # Reglas
            start_type = "Standing" if random.random() < 0.6 else "Rolling"
            formation_lap = random.random() < 0.3
            mandatory_pitstop = random.random() < 0.2
            
            # Físicas
            tire_wear = random.choices(["Off", "1x", "2x", "3x", "5x"], weights=[1, 5, 2, 1, 1])[0]
            fuel_consumption = random.choices(["Off", "1x", "2x", "3x", "5x"], weights=[1, 5, 2, 1, 1])[0]
            damage_level = random.choices(["Off", "Visual", "Performance", "Full"], weights=[1, 2, 5, 2])[0]

            warning = cls._check_headlight_warning(time_of_day, selected_cars)

            # Mapear a Pydantic
            circuit_resp = CircuitResponse.model_validate(circuit)
            cars_resp = [CarClassResponse.model_validate(c) for c in selected_cars]

            combo_resp = ComboResponse(
                id=None,  # Aún no está en BD
                circuit=circuit_resp,
                car_classes=cars_resp,
                weather=weather,
                time_of_day_hour=time_of_day,
                time_multiplier=time_multiplier,
                has_practice=has_practice,
                practice_duration=practice_duration,
                has_qualify=has_qualify,
                qualify_duration=qualify_duration,
                has_warmup=has_warmup,
                warmup_duration=warmup_duration,
                race_type=race_type,
                race_duration=race_duration,
                start_type=start_type,
                formation_lap=formation_lap,
                mandatory_pitstop=mandatory_pitstop,
                tire_wear=tire_wear,
                fuel_consumption=fuel_consumption,
                damage_level=damage_level,
                status="DRAFT", # Temporal
                is_community_proposal=False,
                headlight_warning=warning
            )
            generated.append(combo_resp)

        return generated
