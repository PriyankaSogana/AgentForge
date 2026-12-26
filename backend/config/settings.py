"""
AgentForge AI Framework

Global application settings.

Every module in AgentForge should import
the singleton `settings` object instead
of reading environment variables directly.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator


class Settings(BaseSettings):
    """
    Global configuration for AgentForge.
    """

    # ---------------------------------------------------------
    # Framework
    # ---------------------------------------------------------

    FRAMEWORK_NAME: str = "AgentForge AI"

    VERSION: str = "1.0.0"

    DESCRIPTION: str = (
        "Build, Deploy & Manage Autonomous AI Employees"
    )

    ENVIRONMENT: str = "development"

    DEBUG: bool = False

    # ---------------------------------------------------------
    # CORS
    # ---------------------------------------------------------

    # Comma-separated list of allowed browser origins.
    # Production must set this explicitly (e.g. the Vercel URL).
    CORS_ORIGINS: str = (
        "http://localhost:5173,http://localhost:4173"
    )

    # Optional regex, e.g. for Vercel preview deployments:
    # https://agent-forge-.*-myteam\.vercel\.app
    CORS_ORIGIN_REGEX: str = ""

    # ---------------------------------------------------------
    # Server
    # ---------------------------------------------------------

    HOST: str = "0.0.0.0"

    PORT: int = 8000

    # ---------------------------------------------------------
    # Authentication
    # ---------------------------------------------------------

    JWT_SECRET: str = "CHANGE_ME"

    JWT_ALGORITHM: str = "HS256"

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    JWT_ISSUER: str = "agentforge"
    JWT_AUDIENCE: str = "agentforge-api"

    # ---------------------------------------------------------
    # Database
    # ---------------------------------------------------------

    DATABASE_URL: str = (
    "postgresql+psycopg://agentforge_user:CHANGE_ME"
    "@localhost:5432/agentforge_dev"
)

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, value):
        """Accept Render's postgres:// URL with the installed psycopg 3 driver."""
        if isinstance(value, str):
            if value.startswith("postgres://"):
                return value.replace("postgres://", "postgresql+psycopg://", 1)
            if value.startswith("postgresql://"):
                return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    # ---------------------------------------------------------
    # AI Provider
    # ---------------------------------------------------------

    DEFAULT_PROVIDER: str = "gemini"

    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"

    # Web Search Provider
    TAVILY_API_KEY: str | None = None
    TAVILY_SEARCH_DEPTH: str = "basic"
    TAVILY_MAX_RESULTS: int = 5
    TAVILY_TIMEOUT_SECONDS: int = 15

    GEMINI_TEMPERATURE: float = 0.0
    GEMINI_MAX_OUTPUT_TOKENS: int = 8192

    PROVIDER_GENERATION_TIMEOUT_SECONDS: int = 90
    PROVIDER_MAX_RETRIES: int = 2
    PROVIDER_RETRY_BASE_DELAY_SECONDS: float = 1.0

    # Provider health probes are cached to avoid unnecessary calls.
    PROVIDER_HEALTH_TTL_SECONDS: int = 60
    PROVIDER_HEALTH_TIMEOUT_SECONDS: int = 10

    # ---------------------------------------------------------
    # Runtime
    # ---------------------------------------------------------

    MAX_AGENT_RETRIES: int = 3

    MAX_WORKFLOW_STEPS: int = 100

    DEFAULT_TIMEOUT_SECONDS: int = 300

    WORKFLOW_MAX_CONCURRENCY: int = 3

    # ---------------------------------------------------------
    # User Workspace
    # ---------------------------------------------------------

    WORKSPACE_ROOT: str = "data/workspaces"

    WORKSPACE_MAX_FILE_SIZE_BYTES: int = 10 * 1024 * 1024

    # Container-isolated code execution. Disabled until an immutable,
    # locally available image has been built and configured.
    CONTAINER_EXECUTION_ENABLED: bool = False
    CONTAINER_EXECUTION_IMAGE: str = ""
    CONTAINER_EXECUTION_TIMEOUT_SECONDS: int = 60
    CONTAINER_EXECUTION_MEMORY: str = "512m"
    CONTAINER_EXECUTION_CPUS: str = "1"
    CONTAINER_EXECUTION_PIDS_LIMIT: int = 64
    CONTAINER_EXECUTION_OUTPUT_LIMIT_BYTES: int = 65536
    CONTAINER_RUNTIME_BINARY: str = "docker"

    # ---------------------------------------------------------
    # Persistence (interim SQLite store, replaced in Phase 1)
    # ---------------------------------------------------------

    SQLITE_PATH: str = "agentforge.db"

    # ---------------------------------------------------------
    # Pre-authentication safety switches
    # ---------------------------------------------------------

    # None = auto: enabled in development/testing, disabled
    # everywhere else until real authentication exists.
    ALLOW_UNAUTHENTICATED_EXECUTE: bool | None = None

    # file_reader, file_writer, http_client and web_search are
    # disabled by default until they are sandboxed / replaced
    # with real implementations (Phase 3).
    ENABLE_UNSAFE_TOOLS: bool = False

    # ---------------------------------------------------------
    # Memory
    # ---------------------------------------------------------

    MAX_WORKING_MEMORY_ITEMS: int = 100

    MAX_SESSION_MEMORY_ITEMS: int = 500

    # ---------------------------------------------------------
    # Logging
    # ---------------------------------------------------------

    LOG_LEVEL: str = "INFO"

    LOG_DIRECTORY: str = "logs"

    # ---------------------------------------------------------
    # Telemetry
    # ---------------------------------------------------------

    ENABLE_TELEMETRY: bool = True

    # ---------------------------------------------------------
    # Scheduler
    # ---------------------------------------------------------

    ENABLE_SCHEDULER: bool = True

    # ---------------------------------------------------------
    # Pydantic Configuration
    # ---------------------------------------------------------

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ---------------------------------------------------------
    # Derived values
    # ---------------------------------------------------------

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "production"

    @property
    def is_testing(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "testing"

    @property
    def cors_origins_list(self) -> list[str]:
        return [
            origin.strip().rstrip("/")
            for origin in self.CORS_ORIGINS.split(",")
            if origin.strip()
        ]

    @property
    def unauthenticated_execute_enabled(self) -> bool:
        if self.ALLOW_UNAUTHENTICATED_EXECUTE is not None:
            return self.ALLOW_UNAUTHENTICATED_EXECUTE
        return self.ENVIRONMENT.strip().lower() in (
            "development",
            "testing",
        )

    def startup_problems(self) -> list[str]:
        """
        Configuration problems that must never reach production.
        """
        problems: list[str] = []

        if "*" in self.cors_origins_list:
            problems.append(
                "CORS_ORIGINS must not contain '*' "
                "(credentials are enabled)"
            )

        if self.is_production:

            if (
                self.JWT_SECRET == "CHANGE_ME"
                or len(self.JWT_SECRET) < 32
            ):
                problems.append(
                    "JWT_SECRET must be set to a random "
                    "value of at least 32 characters"
                )

            if self.DEBUG:
                problems.append(
                    "DEBUG must be false in production"
                )

            if self.ENABLE_UNSAFE_TOOLS:
                problems.append(
                    "ENABLE_UNSAFE_TOOLS must be false "
                    "in production"
                )

            if not self.GEMINI_API_KEY:
                problems.append(
                    "GEMINI_API_KEY is not set"
                )

        return problems


    @field_validator("CONTAINER_EXECUTION_TIMEOUT_SECONDS")
    @classmethod
    def validate_container_timeout(cls, value: int) -> int:
        if value < 1 or value > 300:
            raise ValueError("CONTAINER_EXECUTION_TIMEOUT_SECONDS must be between 1 and 300")
        return value

    @field_validator("CONTAINER_EXECUTION_PIDS_LIMIT")
    @classmethod
    def validate_container_pids(cls, value: int) -> int:
        if value < 16 or value > 256:
            raise ValueError("CONTAINER_EXECUTION_PIDS_LIMIT must be between 16 and 256")
        return value

    @field_validator("CONTAINER_EXECUTION_OUTPUT_LIMIT_BYTES")
    @classmethod
    def validate_container_output_limit(cls, value: int) -> int:
        if value < 1024 or value > 1048576:
            raise ValueError("CONTAINER_EXECUTION_OUTPUT_LIMIT_BYTES must be between 1024 and 1048576")
        return value

    @field_validator("WORKFLOW_MAX_CONCURRENCY")
    @classmethod
    def validate_workflow_max_concurrency(cls, value: int) -> int:
        if value < 1 or value > 32:
            raise ValueError(
                "WORKFLOW_MAX_CONCURRENCY must be between 1 and 32"
            )
        return value


@lru_cache
def get_settings() -> Settings:
    """
    Return cached application settings.
    """
    return Settings()


settings = get_settings()