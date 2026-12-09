from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Peramman Parcel Service API"
    app_version: str = "1.0.0"
    environment: str = "development"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/peramman_parcel"
    jwt_secret_key: str = "peramman-dev-secret-key-please-change-in-production-2026"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 1440
    auto_create_tables: bool = True
    auto_seed_demo_data: bool = True

    messaging_provider_mode: str = "sandbox"  # sandbox | twilio | whatsapp_cloud
    messaging_require_approval: bool = True
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""
    whatsapp_api_token: str = ""
    whatsapp_phone_number_id: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
