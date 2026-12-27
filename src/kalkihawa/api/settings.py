"""API settings, read from environment variables (.env locally). Secrets are never printed or logged."""
import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

MODEL_VERSION = "phase3b"  # frozen: the API only shows predictions made by this model version


def _int(name: str, default: int) -> int:
    """A whole-number setting; unset or empty means the default."""
    value = os.getenv(name, "").strip()
    return int(value) if value else default


@dataclass(frozen=True)
class Settings:
    database_url: str = field(repr=False)                # repr=False: never shown in logs or errors
    cors_origins: tuple = ()                             # websites allowed to call the API from a browser
    cache_seconds: int = 60                              # how long a response may be reused
    rate_limit_per_minute: int = 60                      # requests per client per minute
    # proxies in front of the API that add the visitor's address to X-Forwarded-For (Render: 1; locally: 0)
    trusted_proxy_hops: int = 0
    # the assistant: OFF unless ASSISTANT_ENABLED is true. The LLM key is a secret, never shown.
    assistant_enabled: bool = False
    assistant_model: str = "gemini-3.5-flash-lite"
    llm_api_key: str = field(default="", repr=False)
    assistant_per_visitor_per_day: int = 20               # questions per visitor per IST day, then the fixed answer
    assistant_total_per_day: int = 100                    # questions from everyone per IST day, then the fixed answer

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        url = os.getenv("API_DATABASE_URL")
        if not url:
            raise RuntimeError("API_DATABASE_URL is not set (see .env.example)")
        origins = tuple(o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip())
        return cls(database_url=url, cors_origins=origins,
                   cache_seconds=_int("API_CACHE_SECONDS", 60),
                   rate_limit_per_minute=_int("API_RATE_LIMIT_PER_MINUTE", 60),
                   trusted_proxy_hops=_int("TRUSTED_PROXY_HOPS", 0),
                   assistant_enabled=os.getenv("ASSISTANT_ENABLED", "").strip().lower() in ("1", "true", "yes", "on"),
                   assistant_model=os.getenv("ASSISTANT_MODEL", "gemini-3.5-flash-lite"),
                   llm_api_key=os.getenv("LLM_API_KEY", ""),
                   assistant_per_visitor_per_day=_int("ASSISTANT_PER_VISITOR_PER_DAY", 20),
                   assistant_total_per_day=_int("ASSISTANT_TOTAL_PER_DAY", 100))
