from pydantic_settings import BaseSettings
from pydantic import ConfigDict
from typing import Optional
import os


class Settings(BaseSettings):
    """Application settings from environment variables."""
    
    model_config = ConfigDict(env_file=".env", case_sensitive=True)
    
    APP_NAME: str = "AI Council Debate Platform"
    DEBUG: bool = True
    VERSION: str = "1.0.0"
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    DEFAULT_MODEL: str = "cogito:8b"
    OLLAMA_TIMEOUT: int = 60
    OLLAMA_TEMPERATURE: float = 0.7
    
    DATABASE_URL: str = "sqlite:///./debate.db"
    SQLALCHEMY_ECHO: bool = False
    
    CORS_ORIGINS: list = ["http://localhost:8501", "127.0.0.1:8501", "*"]
    CORS_CREDENTIALS: bool = True
    CORS_METHODS: list = ["*"]
    CORS_HEADERS: list = ["*"]
    
    # ==================== API Rate Limiting ====================
    RATE_LIMIT_ENABLED: bool = True
    REQUESTS_PER_MINUTE: int = 60
    
    # ==================== Debate Settings ====================
    MIN_TOPIC_LENGTH: int = 5
    MAX_TOPIC_LENGTH: int = 500
    DEFAULT_DIFFICULTY: str = "normal"  # easy, normal, hard
    MAX_DEBATE_TURNS: int = 6  # 3 rounds of 2 agents
    TURN_DELAY_SECONDS: float = 1.0  # Delay between turns for readability
    
    # ==================== Storage Settings ====================
    DEBATES_ARCHIVE_ENABLED: bool = True  # Enable debate history persistence
    DEBATE_STORAGE_PATH: str = "./debates"  # Directory for debate storage
    MAX_STORED_DEBATES: int = 10000  # Maximum debates to store
    
    # ==================== JWT & Authentication Settings ====================
    JWT_SECRET_KEY: str = "your-secret-key-change-in-production"  # CHANGE IN PRODUCTION!
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_HOURS: int = 24  # 24 hours
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30  # 30 days
    
    # ==================== Email Configuration (for Phase 2) ====================
    SMTP_SERVER: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    EMAIL_FROM: str = "noreply@debateplatform.com"


# Create global settings instance
settings = Settings()


def get_settings() -> Settings:
    """
    Dependency injection function for FastAPI.
    Returns the global settings instance.
    """
    return settings
