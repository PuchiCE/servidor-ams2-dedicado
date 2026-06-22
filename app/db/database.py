"""
app/db/database.py — Configuración del motor de base de datos asíncrono.

Usa SQLAlchemy 2.0 con el dialecto aiosqlite para operaciones async.
"""

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

from config import settings


# Motor async de SQLAlchemy
# echo=True en debug imprime el SQL generado, útil para desarrollo
engine = create_async_engine(
    settings.database_url,
    echo=settings.app_debug,
    connect_args={"check_same_thread": False},
)

# Fábrica de sesiones async
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


class Base(DeclarativeBase):
    """Clase base para todos los modelos ORM del proyecto."""
    pass


async def init_db() -> None:
    """
    Crea todas las tablas en la base de datos si no existen.
    Se llama una vez al arrancar la aplicación.
    """
    # Asegurar que el directorio de datos existe
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.logs_dir.mkdir(parents=True, exist_ok=True)

    async with engine.begin() as conn:
        # Importar modelos aquí para que Base los tenga registrados
        from app.db import models  # noqa: F401
        await conn.run_sync(Base.metadata.create_all)


async def get_db() -> AsyncSession:
    """
    Dependencia de FastAPI para inyectar sesiones de DB en los endpoints.

    Uso en un router:
        async def my_endpoint(db: AsyncSession = Depends(get_db)):
            ...
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
