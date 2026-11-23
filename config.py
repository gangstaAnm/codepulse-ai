"""
Configuration module for CodePulse AI.
Loads settings from environment variables with sensible defaults for Supabase, OAuth, and Security Quotas.
"""
import os
import tempfile
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

class Config:
    BASE_DIR = BASE_DIR
    PORT = int(os.getenv("PORT", 5000))
    DEBUG = os.getenv("DEBUG", "True").lower() in ("true", "1", "yes")
    CODEPULSE_ENV = os.getenv("CODEPULSE_ENV", "development")
    FLASK_SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "codepulse_dev_super_secret_jwt_key_2026")
    CUSTOM_DOMAIN = os.getenv("CUSTOM_DOMAIN", "localhost")
    
    # Supabase Infrastructure
    SUPABASE_URL = os.getenv("SUPABASE_URL", "")
    SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "")
    SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    
    # OAuth Credentials
    GITHUB_CLIENT_ID = os.getenv("GITHUB_CLIENT_ID", "")
    GITHUB_CLIENT_SECRET = os.getenv("GITHUB_CLIENT_SECRET", "")
    GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
    GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
    GITHUB_REDIRECT_URI = os.getenv("GITHUB_REDIRECT_URI", "http://localhost:5000/api/auth/github/callback")
    GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:5000/api/auth/google/callback")
    
    # Development Mock Auth
    MOCK_AUTH_ENABLED = os.getenv("MOCK_AUTH_ENABLED", "true").lower() in ("true", "1", "yes") and CODEPULSE_ENV == "development"
    
    # LLM Settings
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("LLM_API_KEY", "")
    LLM_MODEL = os.getenv("LLM_MODEL", "gemini-1.5-flash")
    
    # Project & Safety Limits
    MAX_PROJECT_SIZE_MB = int(os.getenv("MAX_PROJECT_SIZE_MB", 50))
    MAX_PROJECT_FILES = int(os.getenv("MAX_PROJECT_FILES", 1000))
    MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", 2))
    ANALYSIS_TIMEOUT = int(os.getenv("ANALYSIS_TIMEOUT", 15))
    MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE", 1024 * 1024))  # 1MB
    TEMP_DIR = Path(tempfile.gettempdir()) / "codepulse_analysis"
    
    # Database
    ENABLE_PERSISTENCE = os.getenv("ENABLE_PERSISTENCE", "True").lower() in ("true", "1")
    DB_PATH = BASE_DIR / os.getenv("DB_PATH", "codepulse.db")
    
    # Supported Languages
    SUPPORTED_LANGUAGES = ["python", "java", "c", "cpp", "javascript", "sql"]
    
    # Quality Score Calculation Weights
    WEIGHT_CRITICAL = 15.0
    WEIGHT_HIGH = 8.0
    WEIGHT_MEDIUM = 3.0
    WEIGHT_LOW = 1.0
    WEIGHT_SECURITY_PENALTY = 5.0
