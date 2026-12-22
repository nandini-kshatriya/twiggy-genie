import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR.parent / ".env")
load_dotenv(BACKEND_DIR / ".env")


def _env(name: str, default: str) -> str:
    """Like os.getenv, but a variable left blank in .env counts as unset."""
    raw = os.getenv(name, "").strip()
    return raw or default


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _database_url() -> str:
    url = _env("DATABASE_URL", "")
    if not url:
        return f"sqlite:///{BACKEND_DIR / 'twiggy.db'}"
    # Neon/Render hand out postgres:// or postgresql:// URLs; use the psycopg 3 driver.
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=_database_url)
    jwt_secret: str = field(default_factory=lambda: _env("JWT_SECRET", "dev-only-change-me"))
    jwt_ttl_hours: int = field(default_factory=lambda: int(_env("JWT_TTL_HOURS", "72")))
    data_dir: Path = field(default_factory=lambda: Path(_env("DATA_DIR", str(BACKEND_DIR / "data"))))
    frontend_dist: Path = field(
        default_factory=lambda: Path(_env("FRONTEND_DIST", str(BACKEND_DIR.parent / "frontend" / "dist")))
    )

    # Ordering rules
    preview_ttl_seconds: int = field(default_factory=lambda: int(_env("PREVIEW_TTL_SECONDS", "300")))
    high_value_threshold: int = field(default_factory=lambda: int(_env("HIGH_VALUE_THRESHOLD", "2000")))
    max_item_quantity: int = 20
    enforce_open_hours: bool = field(default_factory=lambda: _bool("ENFORCE_OPEN_HOURS", False))

    # ETA model: prep minutes + haversine distance at an average rider speed + fixed pickup buffer.
    rider_speed_kmph: float = field(default_factory=lambda: float(_env("RIDER_SPEED_KMPH", "25")))
    road_factor: float = 1.3
    pickup_buffer_min: int = 3

    # Order simulator: 1 simulated minute lasts 60 / time_scale real seconds.
    sim_time_scale: float = field(default_factory=lambda: float(_env("SIM_TIME_SCALE", "10")))
    sim_tick_seconds: float = field(default_factory=lambda: float(_env("SIM_TICK_SECONDS", "2")))
    # Real seconds an order stays cancellable (PLACED/ACCEPTED) before the kitchen starts, whatever the time scale.
    cancel_window_seconds: float = field(default_factory=lambda: float(_env("CANCEL_WINDOW_SECONDS", "120")))

    # Agent
    groq_api_key: str = field(default_factory=lambda: _env("GROQ_API_KEY", ""))
    llm_base_url: str = field(default_factory=lambda: _env("LLM_BASE_URL", "https://api.groq.com/openai/v1"))
    llm_model: str = field(default_factory=lambda: _env("LLM_MODEL", "openai/gpt-oss-120b"))
    llm_price_in_per_m: float = field(default_factory=lambda: float(_env("LLM_PRICE_IN_PER_M", "0.15")))
    llm_price_out_per_m: float = field(default_factory=lambda: float(_env("LLM_PRICE_OUT_PER_M", "0.60")))
    # Longest Genie waits on an LLM rate limit before using the rules planner instead.
    llm_max_wait_seconds: float = field(default_factory=lambda: float(_env("LLM_MAX_WAIT_SECONDS", "20")))
    agent_mode: str = field(default_factory=lambda: _env("AGENT_MODE", "auto"))  # auto | llm | rules
    weather_enabled: bool = field(default_factory=lambda: _bool("WEATHER_ENABLED", True))

    public_base_url: str = field(default_factory=lambda: _env("PUBLIC_BASE_URL", "http://localhost:8000"))
    eval_token_enabled: bool = field(default_factory=lambda: _bool("EVAL_TOKEN_ENABLED", True))

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def llm_enabled(self) -> bool:
        if self.agent_mode == "rules":
            return False
        return bool(self.groq_api_key)


settings = Settings()
