"""Koneksi, skema, dan penyimpanan data di MySQL."""
import csv
from dataclasses import dataclass
from datetime import date

import mysql.connector
from mysql.connector import errorcode

from pangan.config import ROOT, Settings
from pangan.pihps import PriceRow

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


def run_sql_file(cursor, filename: str, params: dict | None = None) -> None:
    script = (ROOT / "sql" / filename).read_text(encoding="utf-8")
    for statement in script.split(";\n"):
        if statement.strip():
            cursor.execute(statement, params or ())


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
    """Membuat tabel dan view, lalu mengisi data referensi. Aman dijalankan berulang."""
    cursor = conn.cursor()
    run_sql_file(cursor, "schema.sql")
    run_sql_file(cursor, "views.sql")
    _load_seed(cursor, "provinces.csv", "dim_province")
    _load_seed(cursor, "commodities.csv", "dim_commodity")
    conn.commit()
    cursor.close()


@dataclass(frozen=True)
class SaveResult:
    saved: int
    unknown_provinces: set[str]


def save_prices(conn, commodity_id: int, rows: list[PriceRow]) -> SaveResult:
    """Menyimpan atau memperbarui harga. Pemanggil yang melakukan commit."""
    cursor = conn.cursor()
    cursor.execute("SELECT name, province_id FROM dim_province")
    province_ids = dict(cursor.fetchall())
    known = [
        (commodity_id, province_ids[row.province], row.date, row.price)
        for row in rows
        if row.province in province_ids
    ]
    if known:
        cursor.executemany(
            "INSERT INTO fact_price (commodity_id, province_id, date, price) VALUES (%s, %s, %s, %s) "
            "AS new ON DUPLICATE KEY UPDATE price = new.price",
            known,
        )
    cursor.close()
    return SaveResult(len(known), {row.province for row in rows} - province_ids.keys())


def commodity_ids(conn) -> list[int]:
    cursor = conn.cursor()
    cursor.execute("SELECT commodity_id FROM dim_commodity ORDER BY commodity_id")
    ids = [row[0] for row in cursor.fetchall()]
    cursor.close()
    return ids


def latest_dates(conn) -> dict[int, date]:
    cursor = conn.cursor()
    cursor.execute("SELECT commodity_id, MAX(date) FROM fact_price GROUP BY commodity_id")
    latest = dict(cursor.fetchall())
    cursor.close()
    return latest


def start_run(conn, mode: str) -> int:
    cursor = conn.cursor()
    cursor.execute("INSERT INTO etl_run (mode) VALUES (%s)", (mode,))
    run_id = cursor.lastrowid
    conn.commit()
    cursor.close()
    return run_id


def finish_run(conn, run_id: int, status: str, rows_saved: int, message: str = "") -> None:
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE etl_run SET status = %s, rows_saved = %s, message = %s, finished_at = NOW() "
        "WHERE run_id = %s",
        (status, rows_saved, message, run_id),
    )
    conn.commit()
    cursor.close()
