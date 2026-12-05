"""Configuración leída de variables de entorno o del archivo backend/.env."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    entorno: str = "local"

    supabase_url: str = ""
    supabase_service_role_key: str = ""

    llm_api_key: str = ""
    llm_model: str = "claude-haiku-5-5"
    llm_provider: Literal["gemini", "claude"] = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    cors_origenes: str = "http://localhost:5173"
    frontend_url: str = "http://localhost:5173"  # para armar enlaces de invitación
    max_ifc_mb: int = 50
    motor_simultaneos: int = 2  # IFC procesándose a la vez; en un plan de 1 núcleo, 1

    # Correo saliente (invitaciones). Con Gmail: una contraseña de aplicación.
    smtp_host: str = "smtp.gmail.com"
    smtp_puerto: int = 587
    smtp_usuario: str = ""
    smtp_clave: str = ""
    correo_remitente: str = "BuildBranch"  # nombre que ve quien recibe el correo

    @property
    def lista_cors(self) -> list[str]:
        return [o.strip() for o in self.cors_origenes.split(",") if o.strip()]

    @property
    def jwks_url(self) -> str:
        return f"{self.supabase_url}/auth/v1/.well-known/jwks.json"


@lru_cache
def get_settings() -> Settings:
    return Settings()
