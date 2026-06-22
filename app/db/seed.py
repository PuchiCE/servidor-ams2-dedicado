"""
app/db/seed.py — Script de siembra (seeding) de la base de datos.

Lee los JSON estáticos (circuitos, coches) y los inserta en SQLite
si las tablas están vacías.
"""

import json
import logging
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Circuit, CarClass
from config import settings

logger = logging.getLogger(__name__)


async def seed_catalogs(db: AsyncSession) -> None:
    """Rellena los catálogos base si la base de datos está vacía."""
    
    # 1. Sembrar Circuitos
    circuits_count = await db.scalar(select(lambda: 1).select_from(Circuit).limit(1))
    if not circuits_count:
        circuits_path = settings.data_dir / "circuits.json"
        if circuits_path.exists():
            data = json.loads(circuits_path.read_text(encoding="utf-8"))
            for item in data:
                circuit = Circuit(
                    name=item["name"],
                    country=item.get("country"),
                    length_km=item.get("length_km"),
                    year=item.get("year"),
                    is_kart=item.get("is_kart", False),
                    is_active=item.get("is_active", True)
                )
                db.add(circuit)
            await db.commit()
            logger.info(f"[Seed] {len(data)} circuitos insertados en la base de datos.")
        else:
            logger.warning(f"[Seed] No se encontró {circuits_path}")

    # 2. Sembrar Clases de Coches
    cars_count = await db.scalar(select(lambda: 1).select_from(CarClass).limit(1))
    if not cars_count:
        cars_path = settings.data_dir / "cars.json"
        if cars_path.exists():
            data = json.loads(cars_path.read_text(encoding="utf-8"))
            for item in data:
                car_class = CarClass(
                    name=item["name"],
                    category=item.get("category"),
                    has_headlights=item.get("has_headlights", True),
                    is_active=item.get("is_active", True)
                )
                db.add(car_class)
            await db.commit()
            logger.info(f"[Seed] {len(data)} clases de coches insertadas en la base de datos.")
        else:
            logger.warning(f"[Seed] No se encontró {cars_path}")
