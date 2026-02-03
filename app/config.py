from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Application
    app_name: str = "PlagCheck"
    debug: bool = False
    secret_key: str = "change-me-in-production"
    
    # Database
    database_url: str = "mysql://root:@localhost:3306/plagcheck"
    
    # Redis
    redis_url: str = "redis://localhost:6379/0"
    
    # JWT
    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    
    # Storage
    storage_path: str = "./storage"
    corpus_path: str = "./storage/corpus"
    uploads_path: str = "./storage/uploads"
    reports_path: str = "./storage/reports"
    
    # Rate Limiting
    free_max_words: int = 1000
    free_daily_checks: int = 5
    
    # Registered User (Free Tier)
    registered_max_words: int = 2000
    registered_daily_checks: int = 10
    
    # Plagiarism Engine
    minhash_num_perm: int = 256
    lsh_threshold: float = 0.3
    shingle_size: int = 3
    max_sources_display: int = 10
    
    # LLM Settings
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "phi3:mini"
    ollama_models: Optional[str] = None  # Comma-separated model list
    # FIXED: Ultra-Maksimal mode - Always uses 14 indicators + LLM ensemble
    ai_detection_mode: str = "hybrid"  # Hardcoded - DO NOT CHANGE
    llm_timeout_seconds: int = 30
    
    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
