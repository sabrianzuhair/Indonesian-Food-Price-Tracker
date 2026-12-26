"""Membaca pengaturan koneksi MySQL dari .env."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    user: str
    password: str = field(repr=False)
    database: str


def load_settings(env_file: Path = ROOT / ".env") -> Settings:
    load_dotenv(env_file)  # variabel lingkungan yang sudah ada tetap menang
    names = ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME")
    missing = [name for name in names if os.environ.get(name) is None]
    if missing:
        raise ConfigError(
            f"Pengaturan belum ada: {', '.join(missing)}. Salin .env.example menjadi .env, lalu isi."
        )
    host, port, user, password, database = (os.environ[name] for name in names)
    return Settings(host, int(port), user, password, database)
