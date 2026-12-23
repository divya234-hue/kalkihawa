"""API settings, read from environment variables (.env locally). Secrets are never printed or logged."""
import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

MODEL_VERSION = "phase3b"  # frozen: the API only shows predictions made by this model version


@dataclass(frozen=True)
class Settings:
    database_url: str = field(repr=False)                # repr=False: never shown in logs or errors
    cors_origins: tuple = ()                             # websites allowed to call the API from a browser
    cache_seconds: int = 60                              # how long a response may be reused
    rate_limit_per_minute: int = 60                      # requests per client per minute

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        url = os.getenv("API_DATABASE_URL")
        if not url:
            raise RuntimeError("API_DATABASE_URL is not set (see .env.example)")
        origins = tuple(o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip())
        return cls(database_url=url, cors_origins=origins,
                   cache_seconds=int(os.getenv("API_CACHE_SECONDS", "60")),
                   rate_limit_per_minute=int(os.getenv("API_RATE_LIMIT_PER_MINUTE", "60")))
