from pydantic_settings import BaseSettings
from typing import Optional, List
import secrets


class Settings(BaseSettings):
    """Application settings and configuration."""
    
    # Application
    APP_NAME: str = "FRA Atlas & WebGIS Decision Support System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    SECRET_KEY: str = secrets.token_urlsafe(32)
    
    # Security
    JWT_SECRET: str = secrets.token_urlsafe(32)
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # CORS
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:8000",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:8000",
    ]
    
    # Database
    DATABASE_URL: str = "postgresql://fra_user:fra_password@localhost:5432/fra_atlas"
    DATABASE_ECHO: bool = False
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Message Queue
    RABBITMQ_URL: str = "amqp://fra_user:fra_password@localhost:5672/"
    
    # Object Storage (MinIO)
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "fra_admin"
    MINIO_SECRET_KEY: str = "fra_password"
    MINIO_BUCKET_NAME: str = "fra-documents"
    MINIO_SECURE: bool = False
    
    # File Upload
    MAX_FILE_SIZE: int = 50 * 1024 * 1024  # 50MB
    ALLOWED_FILE_TYPES: List[str] = [
        "application/pdf",
        "image/jpeg",
        "image/jpg", 
        "image/png",
        "image/tiff",
        "image/bmp"
    ]
    
    # AI/ML Models
    TESSERACT_PATH: Optional[str] = None
    SPACY_MODEL: str = "en_core_web_sm"
    AI_MODELS_PATH: str = "./ai_models"
    
    # Google Earth Engine
    GOOGLE_EARTH_ENGINE_KEY: Optional[str] = None
    GOOGLE_EARTH_ENGINE_SERVICE_ACCOUNT: Optional[str] = None
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    # Rate Limiting
    RATE_LIMIT_PER_MINUTE: int = 60
    
    # Pagination
    DEFAULT_PAGE_SIZE: int = 20
    MAX_PAGE_SIZE: int = 100
    
    # External APIs
    GOVERNMENT_SCHEME_API_URL: Optional[str] = None
    SATELLITE_DATA_API_URL: Optional[str] = None
    
    # Feature Flags
    ENABLE_OCR_PROCESSING: bool = True
    ENABLE_ASSET_DETECTION: bool = True
    ENABLE_SCHEME_INTEGRATION: bool = True
    ENABLE_REAL_TIME_PROCESSING: bool = True
    
    # Monitoring
    PROMETHEUS_ENABLED: bool = False
    PROMETHEUS_PORT: int = 8001
    
    # Email Configuration (for notifications)
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_USE_TLS: bool = True
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# Create global settings instance
settings = Settings()