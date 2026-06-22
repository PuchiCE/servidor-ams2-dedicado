"""
main.py — Punto de entrada del AMS2 Control Center.

Arranca la aplicación FastAPI con Uvicorn, registra todos los routers,
inicializa la base de datos y el ServerManager.
"""

import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from config import settings
from app.db.database import init_db, get_db
from app.db.seed import seed_catalogs
from app.core.server_manager import init_server_manager
from app.api.server import router as server_router, ws_router


# ===========================================================
# Configuración de logging
# ===========================================================

def setup_logging() -> None:
    """Configura el sistema de logging de la aplicación."""
    settings.logs_dir.mkdir(parents=True, exist_ok=True)

    log_format = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    log_level = logging.DEBUG if settings.app_debug else logging.INFO

    handlers: list[logging.Handler] = [
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(settings.logs_dir / "app.log", encoding="utf-8"),
    ]

    logging.basicConfig(level=log_level, format=log_format, handlers=handlers)

    # Reducir verbosidad de librerías externas
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.INFO if settings.app_debug else logging.WARNING
    )


setup_logging()
logger = logging.getLogger(__name__)


# ===========================================================
# Lifespan: código que se ejecuta al arrancar y al apagar la app
# ===========================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Gestor del ciclo de vida de FastAPI.
    - Al ARRANCAR: inicializa DB y ServerManager.
    - Al APAGAR: detiene el proceso AMS2 si sigue corriendo.
    """
    logger.info("=" * 60)
    logger.info("  AMS2 Control Center — Arrancando")
    logger.info("=" * 60)

    # 1. Crear directorios necesarios
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.logs_dir.mkdir(parents=True, exist_ok=True)
    Path("static/css").mkdir(parents=True, exist_ok=True)
    Path("static/js").mkdir(parents=True, exist_ok=True)
    Path("static/img").mkdir(parents=True, exist_ok=True)
    Path("templates").mkdir(parents=True, exist_ok=True)

    # 2. Inicializar la base de datos (crea las tablas si no existen)
    logger.info("Inicializando base de datos SQLite...")
    await init_db()
    
    # 2.5 Sembrar catálogos si la DB está vacía
    from app.db.database import AsyncSessionLocal
    async with AsyncSessionLocal() as db:
        await seed_catalogs(db)
        
    logger.info("Base de datos lista.")

    # 3. Inicializar el gestor del servidor AMS2
    logger.info(f"Inicializando ServerManager. EXE: {settings.ams2_server_exe_path}")
    init_server_manager(settings.ams2_server_exe_path)
    logger.info("ServerManager listo.")

    logger.info(f"Interfaz disponible en: http://{settings.app_host}:{settings.app_port}")
    logger.info(f"Documentación API:      http://{settings.app_host}:{settings.app_port}/docs")

    yield  # La app está corriendo

    # --- Al apagar ---
    logger.info("AMS2 Control Center — Apagando...")
    # El ServerManager detectará la terminación del proceso via _wait_for_exit


# ===========================================================
# Creación de la instancia FastAPI
# ===========================================================

app = FastAPI(
    title="AMS2 Control Center",
    description=(
        "Centro de Control Web para el Servidor Dedicado de Automobilista 2. "
        "Gestiona el servidor, combos, récords de tiempo, liguilla y Discord."
    ),
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)


# ===========================================================
# Registro de routers
# ===========================================================

# API REST del módulo de servidor
app.include_router(server_router)

# WebSocket de consola en tiempo real
app.include_router(ws_router)

# (Fases 4-5: aquí se añadirán los routers de records, discord, admin)
from app.api.combos import router as combos_router
from app.api.championships import router as championships_router
# from app.api.records import router as records_router
# from app.api.league import router as league_router
# from app.api.discord_pub import router as discord_router
# from app.api.admin import router as admin_router
app.include_router(combos_router)
app.include_router(championships_router)
# app.include_router(records_router)
# ...


# ===========================================================
# Archivos estáticos y templates (se activarán en Fase 4)
# ===========================================================

# Solo montar si el directorio existe (evita error en arranque inicial)
_static_path = Path("static")
if _static_path.exists():
    app.mount("/static", StaticFiles(directory="static"), name="static")

templates = Jinja2Templates(directory="templates")


# ===========================================================
# Ruta raíz — sirve el panel de control
# ===========================================================

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def root(request: Request):
    """
    Sirve el panel de control principal.
    Si el template aún no existe (Fase 1-3), devuelve una página de bienvenida.
    """
    template_path = Path("templates/index.html")
    if template_path.exists():
        return templates.TemplateResponse("index.html", {"request": request})

    # Página temporal hasta que se construya el frontend en Fase 4
    html = """
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <title>AMS2 Control Center</title>
        <style>
            body { font-family: monospace; background: #0d0d0d; color: #00ff88;
                   display: flex; align-items: center; justify-content: center;
                   height: 100vh; margin: 0; flex-direction: column; gap: 16px; }
            h1 { font-size: 2rem; }
            a { color: #00aaff; }
            p { color: #888; }
        </style>
    </head>
    <body>
        <h1>🏎️ AMS2 Control Center</h1>
        <p>Backend en funcionamiento. Frontend en construcción (Fase 4).</p>
        <a href="/docs">→ Explorar la API (Swagger UI)</a>
        <a href="/redoc">→ Documentación ReDoc</a>
    </body>
    </html>
    """
    return HTMLResponse(content=html)


@app.get("/api/health", tags=["System"])
async def health_check() -> JSONResponse:
    """Endpoint de health check para verificar que la app responde."""
    return JSONResponse({"status": "ok", "app": "AMS2 Control Center", "version": "0.1.0"})


# ===========================================================
# Arranque directo con Uvicorn
# ===========================================================

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.app_debug,
        # reload_dirs necesario para que el hot-reload no intente recargar el .exe del servidor
        reload_excludes=["data/*", "logs/*"] if settings.app_debug else [],
        log_level="debug" if settings.app_debug else "info",
    )
