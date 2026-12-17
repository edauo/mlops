from typing import Literal

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MEI_", env_file=".env", extra="ignore")

    db_host: str = "127.0.0.1"
    db_port: int = Field(default=55432, ge=1, le=65535)
    db_user: str = "mei_dev"
    db_name: str = "mei"
    db_password: SecretStr = SecretStr("")
    db_admin_user: str = ""
    db_admin_password: SecretStr = SecretStr("")
    db_pipeline_user: str = "mei_writer"
    db_pipeline_password: SecretStr = SecretStr("")
    db_reader_password: SecretStr = SecretStr("")
    api_port: int = Field(default=8003, ge=1, le=65535)
    ui_port: int = Field(default=8503, ge=1, le=65535)
    backend_url: str = "http://127.0.0.1:8003"
    llm_provider: Literal["ollama", "openai_compatible"] = "ollama"
    llm_base_url: str = "http://127.0.0.1:11434"
    llm_model: str = "qwen2.5:7b"
    # Ollama garde le modèle chargé entre deux requêtes ; réponses bornées pour rester rapides.
    llm_keep_alive: str = "30m"
    llm_num_predict: int = Field(default=300, ge=32, le=4096)
    llm_api_key: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("MEI_LLM_API_KEY", "NVIDIA_API_KEY"),
    )
    rag_index_path: str = "outputs/rag/index.joblib"
    ml_api_key: SecretStr = SecretStr('')
    ml_model_dir: str = 'outputs/mlops/production'

    def database_parameters(self) -> dict:
        return {
            "host": self.db_host,
            "port": self.db_port,
            "user": self.db_user,
            "database": self.db_name,
            "password": self.db_password.get_secret_value(),
        }

    def admin_database_parameters(self) -> dict:
        return {
            "host": self.db_host,
            "port": self.db_port,
            "user": self.db_admin_user or self.db_user,
            "database": self.db_name,
            "password": (self.db_admin_password if self.db_admin_user else self.db_password).get_secret_value(),
        }

    def pipeline_database_parameters(self) -> dict:
        return {
            "host": self.db_host,
            "port": self.db_port,
            "user": self.db_pipeline_user or self.db_user,
            "database": self.db_name,
            "password": (self.db_pipeline_password if self.db_pipeline_password.get_secret_value()
                         else self.db_password).get_secret_value(),
        }

    def reader_role_password(self) -> str:
        return (self.db_reader_password if self.db_reader_password.get_secret_value()
                else self.db_password).get_secret_value()

