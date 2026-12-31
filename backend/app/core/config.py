from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "EduRec"
    APP_TAGLINE: str = "Your Academic Records. Securely Stored. Accessible Anywhere."
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # Defaults to SQLite for zero-config local dev; set PostgreSQL URL in .env / Docker / AWS
    DATABASE_URL: str = "sqlite:///./eduvault.db"

    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    JWT_SECRET_KEY: str = "eduvault-dev-secret-change-in-production-64-chars-minimum-0123456789"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14
    KEY_ENCRYPTION_MASTER_SECRET: str = "eduvault-dev-master-encryption-secret-change-me"

    FRONTEND_URL: str = "http://localhost:5173"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    STORAGE_BACKEND: str = "local"
    LOCAL_STORAGE_DIR: str = "./storage"
    AWS_S3_BUCKET: str = ""
    AWS_REGION: str = "us-east-1"

    STRIPE_SECRET_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = "whsec_eduvault_dev_stripe"
    PAYSTACK_SECRET_KEY: str = ""
    PAYSTACK_WEBHOOK_SECRET: str = "whsec_eduvault_dev_paystack"
    FLUTTERWAVE_SECRET_KEY: str = ""
    FLUTTERWAVE_WEBHOOK_HASH: str = "whsec_eduvault_dev_flutterwave"
    REVENUECAT_API_KEY: str = ""
    REVENUECAT_WEBHOOK_SECRET: str = "whsec_eduvault_dev_revenuecat"
    DEFAULT_TRANSCRIPT_PLATFORM_FEE_PERCENT: float = 5.0

    BLOCKCHAIN_ANCHOR_ENABLED: bool = False
    HYPERLEDGER_GATEWAY_URL: str = ""

    # Optional AI Assistant (falls back to built-in workflow guide when ASSISTANT_API_KEY is empty)
    ASSISTANT_LLM_PROVIDER: str = ""  # "gemini" or "openai"
    ASSISTANT_API_KEY: str = ""
    ASSISTANT_MODEL: str = ""

    # Email / SMTP Delivery (leave SMTP_HOST blank in dev/test to skip outbound email)
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@eduvault.org"
    SMTP_FROM_NAME: str = "EduRec"
    SMTP_USE_TLS: bool = True
    SMTP_USE_SSL: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def storage_path(self) -> Path:
        path = Path(self.LOCAL_STORAGE_DIR).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    def validate_production_settings(self) -> None:
        if (self.APP_ENV or "").strip().lower() != "production":
            return
        if "change-in-production" in self.JWT_SECRET_KEY or self.JWT_SECRET_KEY.startswith("replace-with-") or len(self.JWT_SECRET_KEY) < 32:
            raise RuntimeError("JWT_SECRET_KEY must be set to a strong 32+ char secret in production.")
        if "change-me" in self.KEY_ENCRYPTION_MASTER_SECRET or self.KEY_ENCRYPTION_MASTER_SECRET.startswith("replace-with-"):
            raise RuntimeError("KEY_ENCRYPTION_MASTER_SECRET must be set to a secure secret in production.")
        if (self.STORAGE_BACKEND or "").strip().lower() == "s3" and not self.AWS_S3_BUCKET.strip():
            raise RuntimeError("AWS_S3_BUCKET must be configured when STORAGE_BACKEND='s3'.")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
