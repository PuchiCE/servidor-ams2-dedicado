"""
app/db/models.py — Modelos ORM de SQLAlchemy.

Define las 11 tablas del esquema relacional de AMS2 Control Center.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


# ===========================================================
# TABLA: circuits — Catálogo de Circuitos
# ===========================================================
class Circuit(Base):
    __tablename__ = "circuits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    country: Mapped[Optional[str]] = mapped_column(String(100))
    length_km: Mapped[Optional[float]] = mapped_column(Float)
    year: Mapped[Optional[int]] = mapped_column(Integer)
    # TRUE si es circuito de karts (excluido para grids grandes)
    is_kart: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relaciones
    combo_sessions: Mapped[list["ComboSession"]] = relationship(back_populates="circuit")
    lap_records: Mapped[list["LapRecord"]] = relationship(back_populates="circuit")

    def __repr__(self) -> str:
        return f"<Circuit id={self.id} name={self.name!r}>"


# ===========================================================
# TABLA: car_classes — Catálogo de Coches/Clases
# ===========================================================
class CarClass(Base):
    __tablename__ = "car_classes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    category: Mapped[Optional[str]] = mapped_column(String(100))
    # REGLA DE NEGOCIO: FALSE = incompatible con sesiones nocturnas
    has_headlights: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relaciones
    combo_cars: Mapped[list["ComboCar"]] = relationship(back_populates="car_class")
    lap_records: Mapped[list["LapRecord"]] = relationship(back_populates="car_class")

    def __repr__(self) -> str:
        return f"<CarClass id={self.id} name={self.name!r}>"


# ===========================================================
# TABLA: combo_sessions — Sesiones de Juego (Combos)
# ===========================================================
class ComboSession(Base):
    __tablename__ = "combo_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    circuit_id: Mapped[int] = mapped_column(ForeignKey("circuits.id"), nullable=False)

    # Condiciones de la sesión
    weather: Mapped[str] = mapped_column(String(50), default="Clear")
    # Hora de inicio 0.0–24.0. >=18.0 o <6.0 = nocturno
    time_of_day_hour: Mapped[float] = mapped_column(Float, default=14.0)
    time_multiplier: Mapped[float] = mapped_column(Float, default=1.0)
    
    # --- Sesiones ---
    has_practice: Mapped[bool] = mapped_column(Boolean, default=True)
    practice_duration: Mapped[int] = mapped_column(Integer, default=30)  # Minutos
    has_qualify: Mapped[bool] = mapped_column(Boolean, default=True)
    qualify_duration: Mapped[int] = mapped_column(Integer, default=15)   # Minutos
    has_warmup: Mapped[bool] = mapped_column(Boolean, default=False)
    warmup_duration: Mapped[int] = mapped_column(Integer, default=5)     # Minutos
    
    # --- Carrera ---
    race_type: Mapped[str] = mapped_column(String, default="Laps")       # Laps o Minutes
    race_duration: Mapped[int] = mapped_column(Integer, default=10)      # Cantidad (Vueltas o Minutos)
    
    # --- Reglas ---
    start_type: Mapped[str] = mapped_column(String, default="Standing")  # Standing o Rolling
    formation_lap: Mapped[bool] = mapped_column(Boolean, default=False)
    mandatory_pitstop: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # --- Físicas ---
    tire_wear: Mapped[str] = mapped_column(String, default="1x")         # Off, 1x, 2x...
    fuel_consumption: Mapped[str] = mapped_column(String, default="1x")  # Off, 1x, 2x...
    damage_level: Mapped[str] = mapped_column(String, default="Performance") # Off, Visual, Performance, Full
    
    # Estado en el ciclo de vida del combo
    # Valores: QUEUED | ACTIVE | FINISHED | CANCELLED
    status: Mapped[str] = mapped_column(String(20), default="QUEUED", nullable=False)

    # Liguilla
    league_season_id: Mapped[Optional[int]] = mapped_column(ForeignKey("league_seasons.id"))
    queue_position: Mapped[Optional[int]] = mapped_column(Integer)

    # Propuestas de la comunidad
    is_community_proposal: Mapped[bool] = mapped_column(Boolean, default=False)
    proposed_by_discord_name: Mapped[Optional[str]] = mapped_column(String(200))

    # REGLA DE NEGOCIO: "REVISAR LUCES" si sesión nocturna + coche sin faros
    headlight_warning: Mapped[Optional[str]] = mapped_column(String(50))

    # Auditoría temporal
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    # Relaciones
    circuit: Mapped["Circuit"] = relationship(back_populates="combo_sessions")
    league_season: Mapped[Optional["LeagueSeason"]] = relationship(back_populates="combo_sessions")
    combo_cars: Mapped[list["ComboCar"]] = relationship(back_populates="combo_session", cascade="all, delete-orphan")
    session_results: Mapped[list["SessionResult"]] = relationship(back_populates="combo_session", cascade="all, delete-orphan")
    lap_records: Mapped[list["LapRecord"]] = relationship(back_populates="combo_session")
    discord_posts: Mapped[list["DiscordPost"]] = relationship(back_populates="combo_session")
    league_points: Mapped[list["LeaguePoint"]] = relationship(back_populates="combo_session")

    @property
    def is_night_session(self) -> bool:
        """True si la hora de la sesión es nocturna (antes de las 6h o después de las 18h)."""
        return self.time_of_day_hour < 6.0 or self.time_of_day_hour >= 18.0

    def __repr__(self) -> str:
        return f"<ComboSession id={self.id} status={self.status!r}>"


# ===========================================================
# TABLA: combos_cars — Relación M:N Combo ↔ Coches
# ===========================================================
class ComboCar(Base):
    __tablename__ = "combos_cars"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    combo_session_id: Mapped[int] = mapped_column(ForeignKey("combo_sessions.id"), nullable=False)
    car_class_id: Mapped[int] = mapped_column(ForeignKey("car_classes.id"), nullable=False)

    # Relaciones
    combo_session: Mapped["ComboSession"] = relationship(back_populates="combo_cars")
    car_class: Mapped["CarClass"] = relationship(back_populates="combo_cars")


# ===========================================================
# TABLA: drivers — Pilotos Conocidos
# ===========================================================
class Driver(Base):
    __tablename__ = "drivers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    steam_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    steam_name: Mapped[str] = mapped_column(String(200), nullable=False)
    discord_name: Mapped[Optional[str]] = mapped_column(String(200))
    is_banned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relaciones
    bans: Mapped[list["BannedDriver"]] = relationship(back_populates="driver", cascade="all, delete-orphan")
    lap_records: Mapped[list["LapRecord"]] = relationship(back_populates="driver")
    session_results: Mapped[list["SessionResult"]] = relationship(back_populates="driver")
    league_points: Mapped[list["LeaguePoint"]] = relationship(back_populates="driver")

    def __repr__(self) -> str:
        return f"<Driver id={self.id} steam_name={self.steam_name!r}>"


# ===========================================================
# TABLA: banned_drivers — Lista Negra Persistente
# ===========================================================
class BannedDriver(Base):
    __tablename__ = "banned_drivers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"), nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text)
    banned_by: Mapped[Optional[str]] = mapped_column(String(200))
    banned_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    # NULL = ban permanente; fecha = ban temporal con expiración
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    is_permanent: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relaciones
    driver: Mapped["Driver"] = relationship(back_populates="bans")

    def __repr__(self) -> str:
        return f"<BannedDriver driver_id={self.driver_id} permanent={self.is_permanent}>"


# ===========================================================
# TABLA: lap_records — Base de Datos de Tiempos
# ===========================================================
class LapRecord(Base):
    __tablename__ = "lap_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"), nullable=False)
    circuit_id: Mapped[int] = mapped_column(ForeignKey("circuits.id"), nullable=False)
    car_class_id: Mapped[int] = mapped_column(ForeignKey("car_classes.id"), nullable=False)
    combo_session_id: Mapped[Optional[int]] = mapped_column(ForeignKey("combo_sessions.id"))
    # Tiempo en milisegundos (evita errores de punto flotante)
    lap_time_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    set_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # Relaciones
    driver: Mapped["Driver"] = relationship(back_populates="lap_records")
    circuit: Mapped["Circuit"] = relationship(back_populates="lap_records")
    car_class: Mapped["CarClass"] = relationship(back_populates="lap_records")
    combo_session: Mapped[Optional["ComboSession"]] = relationship(back_populates="lap_records")

    def __repr__(self) -> str:
        return f"<LapRecord driver_id={self.driver_id} time_ms={self.lap_time_ms}>"


# ===========================================================
# TABLA: session_results — Resultados de Carrera
# ===========================================================
class SessionResult(Base):
    __tablename__ = "session_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    combo_session_id: Mapped[int] = mapped_column(ForeignKey("combo_sessions.id"), nullable=False)
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"), nullable=False)
    finish_position: Mapped[int] = mapped_column(Integer, nullable=False)
    total_laps_completed: Mapped[int] = mapped_column(Integer, default=0)
    best_lap_time_ms: Mapped[Optional[int]] = mapped_column(Integer)
    total_race_time_ms: Mapped[Optional[int]] = mapped_column(Integer)
    did_not_finish: Mapped[bool] = mapped_column(Boolean, default=False)
    # Datos para el generador de crónicas
    incidents_count: Mapped[int] = mapped_column(Integer, default=0)
    collisions_count: Mapped[int] = mapped_column(Integer, default=0)
    track_limits_violations: Mapped[int] = mapped_column(Integer, default=0)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # Relaciones
    combo_session: Mapped["ComboSession"] = relationship(back_populates="session_results")
    driver: Mapped["Driver"] = relationship(back_populates="session_results")

    def __repr__(self) -> str:
        return f"<SessionResult combo={self.combo_session_id} driver={self.driver_id} pos={self.finish_position}>"


# ===========================================================
# TABLA: league_seasons — Temporadas de Liguilla
# ===========================================================
class LeagueSeason(Base):
    __tablename__ = "league_seasons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    # Sistema de puntos dinámico basado en participación:
    # El 1º recibe N puntos (N = pilotos que iniciaron), el 2º N-1, etc.
    # Este campo documenta la regla como texto; el cálculo es en points_engine.py
    points_system: Mapped[str] = mapped_column(
        String(50), default="DYNAMIC_PARTICIPATION"
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # Relaciones
    combo_sessions: Mapped[list["ComboSession"]] = relationship(back_populates="league_season")
    league_points: Mapped[list["LeaguePoint"]] = relationship(back_populates="league_season")

    def __repr__(self) -> str:
        return f"<LeagueSeason id={self.id} name={self.name!r} active={self.is_active}>"


# ===========================================================
# TABLA: league_points — Puntos por Sesión
# ===========================================================
class LeaguePoint(Base):
    __tablename__ = "league_points"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"), nullable=False)
    league_season_id: Mapped[int] = mapped_column(ForeignKey("league_seasons.id"), nullable=False)
    combo_session_id: Mapped[int] = mapped_column(ForeignKey("combo_sessions.id"), nullable=False)
    points_earned: Mapped[int] = mapped_column(Integer, nullable=False)
    finish_position: Mapped[int] = mapped_column(Integer, nullable=False)
    # Nº de pilotos que iniciaron la carrera (base del cálculo dinámico)
    total_starters: Mapped[int] = mapped_column(Integer, nullable=False)
    earned_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # Relaciones
    driver: Mapped["Driver"] = relationship(back_populates="league_points")
    league_season: Mapped["LeagueSeason"] = relationship(back_populates="league_points")
    combo_session: Mapped["ComboSession"] = relationship(back_populates="league_points")

    def __repr__(self) -> str:
        return f"<LeaguePoint driver={self.driver_id} pts={self.points_earned}>"


# ===========================================================
# TABLA: discord_posts — Log de Publicaciones a Discord
# ===========================================================
class DiscordPost(Base):
    __tablename__ = "discord_posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    combo_session_id: Mapped[Optional[int]] = mapped_column(ForeignKey("combo_sessions.id"))
    # Tipo: EVENT_LAUNCH | SESSION_RESULTS | CHRONICLE
    post_type: Mapped[str] = mapped_column(String(50), nullable=False)
    webhook_url: Mapped[str] = mapped_column(Text, nullable=False)
    # El JSON enviado a Discord, guardado para auditoría
    payload_json: Mapped[Optional[str]] = mapped_column(Text)
    http_status_code: Mapped[Optional[int]] = mapped_column(Integer)
    sent_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # Relaciones
    combo_session: Mapped[Optional["ComboSession"]] = relationship(back_populates="discord_posts")

    def __repr__(self) -> str:
        return f"<DiscordPost type={self.post_type!r} status={self.http_status_code}>"


# ===========================================================
# TABLA: app_settings — Configuración KV desde la UI
# ===========================================================
class AppSetting(Base):
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    value: Mapped[Optional[str]] = mapped_column(Text)
    description: Mapped[Optional[str]] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    def __repr__(self) -> str:
        return f"<AppSetting key={self.key!r} value={self.value!r}>"


# ===========================================================
# TABLA: server_logs — Log Interno de Eventos del Centro de Control
# ===========================================================
class ServerLog(Base):
    __tablename__ = "server_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # Niveles: INFO | WARNING | ERROR | ACTION
    log_level: Mapped[str] = mapped_column(String(20), default="INFO")
    # Fuente: SERVER_MANAGER | CONFIG_PARSER | DISCORD | ADMIN | SYSTEM
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    def __repr__(self) -> str:
        return f"<ServerLog [{self.log_level}] {self.source}: {self.message[:50]!r}>"


# ===========================================================
# TABLA: championships — Campeonatos
# ===========================================================
class Championship(Base):
    __tablename__ = "championships"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    # Status: DRAFT | ACTIVE | FINISHED
    status: Mapped[str] = mapped_column(String(20), default="DRAFT", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # Relaciones
    rounds: Mapped[list["ChampionshipRound"]] = relationship(
        back_populates="championship", cascade="all, delete-orphan",
        order_by="ChampionshipRound.round_number"
    )

    def __repr__(self) -> str:
        return f"<Championship id={self.id} name={self.name!r} status={self.status!r}>"


# ===========================================================
# TABLA: championship_rounds — Rondas de un Campeonato
# ===========================================================
class ChampionshipRound(Base):
    __tablename__ = "championship_rounds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    championship_id: Mapped[int] = mapped_column(ForeignKey("championships.id"), nullable=False)
    combo_session_id: Mapped[int] = mapped_column(ForeignKey("combo_sessions.id"), nullable=False)
    round_number: Mapped[int] = mapped_column(Integer, nullable=False)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relaciones
    championship: Mapped["Championship"] = relationship(back_populates="rounds")
    combo_session: Mapped["ComboSession"] = relationship()

    def __repr__(self) -> str:
        return f"<ChampionshipRound champ={self.championship_id} round={self.round_number}>"


