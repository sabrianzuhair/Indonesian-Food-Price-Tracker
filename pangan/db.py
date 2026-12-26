"""Koneksi, skema, dan penyimpanan data di MySQL."""
import csv

import mysql.connector
from mysql.connector import errorcode

from pangan.config import ROOT, Settings

SEED_DIR = ROOT / "data" / "seed"


class DatabaseUnavailable(Exception):
    pass


def _open(settings: Settings, database: str | None):
    try:
        return mysql.connector.connect(
            host=settings.host,
            port=settings.port,
            user=settings.user,
            password=settings.password,
            database=database,
            connection_timeout=10,
            use_pure=True,
        )
    except mysql.connector.Error as error:
        if error.errno == errorcode.ER_BAD_DB_ERROR:
            hint = f"Database {database} belum ada. Jalankan: python -m pangan init"
        elif error.errno == errorcode.ER_ACCESS_DENIED_ERROR:
            hint = "MySQL menolak DB_USER atau DB_PASSWORD. Periksa file .env."
        else:
            hint = (
                f"MySQL di {settings.host}:{settings.port} tidak bisa dihubungi. "
                "Nyalakan MySQL di Laragon, lalu coba lagi."
            )
        raise DatabaseUnavailable(hint) from error


def connect(settings: Settings):
    return _open(settings, settings.database)


def create_database(settings: Settings) -> None:
    connection = _open(settings, None)
    try:
        name = settings.database.replace("`", "``")
        connection.cursor().execute(
            f"CREATE DATABASE IF NOT EXISTS `{name}` CHARACTER SET utf8mb4"
        )
    finally:
        connection.close()


def run_sql_file(cursor, filename: str) -> None:
    script = (ROOT / "sql" / filename).read_text(encoding="utf-8")
    for statement in script.split(";\n"):
        if statement.strip():
            cursor.execute(statement)


def _load_seed(cursor, filename: str, table: str) -> None:
    with open(SEED_DIR / filename, encoding="utf-8", newline="") as file:
        header, *rows = csv.reader(file)
    updates = ", ".join(f"{column} = new.{column}" for column in header[1:])
    cursor.executemany(
        f"INSERT INTO {table} ({', '.join(header)}) VALUES ({', '.join(['%s'] * len(header))}) "
        f"AS new ON DUPLICATE KEY UPDATE {updates}",
        rows,
    )


def init_schema(conn) -> None:
    """Membuat tabel dan mengisi data referensi. Aman dijalankan berulang."""
    cursor = conn.cursor()
    run_sql_file(cursor, "schema.sql")
    _load_seed(cursor, "provinces.csv", "dim_province")
    _load_seed(cursor, "commodities.csv", "dim_commodity")
    conn.commit()
    cursor.close()
