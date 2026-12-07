import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    DATABASE_PATH = os.environ.get(
        "DATABASE_PATH",
        str(BASE_DIR / "instance" / "scppms.db"),
    )
    OCCUPANCY_SENSOR_FEED = None
    ENABLE_SIMULATED_GATE_ADAPTERS = False
    DEBUG = False
    TESTING = False


class DevelopmentConfig(Config):
    DEBUG = True
    ENABLE_SIMULATED_GATE_ADAPTERS = True


class TestingConfig(Config):
    TESTING = True
