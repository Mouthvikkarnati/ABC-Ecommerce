"""
Configuration for Payment Simulator
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from the backend directory.
BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / ".env")

class Settings:
    """Application settings"""
    APP_NAME = "Payment Simulator"
    VERSION = "3.0"
    PORT = 9000
    
    # Database - load from .env file with proper path resolution
    DATABASE_URL = os.getenv(
        "DATABASE_URL",
        "sqlite:///./shopping.db"
    )
    API_KEY = os.getenv("PAYMENT_API_KEY", "")
    
    # Payment Gateway Configuration
    GATEWAY_BASE_URL = os.getenv(
        "GATEWAY_BASE_URL", "http://127.0.0.1:9000"
    )
    # API
    API_TITLE = "Payment Simulator (Port 9000)"
    API_DESCRIPTION = "Payment simulator called when a customer submits payment"

settings = Settings()
