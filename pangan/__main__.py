"""Perintah baris: python -m pangan init | backfill | daily | spikes"""
import argparse
import sys
from datetime import date

import mysql.connector

from pangan import analysis, config, db, pihps, pipeline

KNOWN_PROBLEMS = (
    config.ConfigError,
    db.DatabaseUnavailable,
    pihps.FetchError,
    pihps.FormatError,
    pipeline.AlreadyRunning,
    pipeline.NeedsBackfill,
    mysql.connector.Error,
)


def _init(settings: config.Settings, args: argparse.Namespace) -> None:
    db.create_database(settings)
    conn = db.connect(settings)
    try:
        db.init_schema(conn)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT (SELECT COUNT(*) FROM dim_province), (SELECT COUNT(*) FROM dim_commodity)"
        )
        provinces, commodities = cursor.fetchone()
    finally:
        conn.close()
    print(f"{provinces} provinsi, {commodities} komoditas siap di database {settings.database}")


def _backfill(settings: config.Settings, args: argparse.Namespace) -> None:
    conn = db.connect(settings)
    try:
        saved = pipeline.run_backfill(conn, args.start, args.end or date.today())
    finally:
        conn.close()
    print(f"Selesai: {_number(saved)} harga tersimpan")


def _daily(settings: config.Settings, args: argparse.Namespace) -> None:
    conn = db.connect(settings)
    try:
        saved = pipeline.run_daily(conn, date.today())
    finally:
        conn.close()
    print(f"Selesai: {_number(saved)} harga tersimpan atau diperbarui")


def _spikes(settings: config.Settings, args: argparse.Namespace) -> None:
    conn = db.connect(settings)
    try:
        analysis.refresh_spikes(conn, db.commodity_ids(conn))
        conn.commit()
    finally:
        conn.close()
    print("Selesai: lonjakan dihitung ulang")


def _number(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pangan", description="Pelacak harga pangan Indonesia")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="buat database dan data referensi").set_defaults(run=_init)
    backfill = commands.add_parser("backfill", help="tarik data historis; bisa dilanjutkan bila terputus")
    backfill.add_argument("--start", type=date.fromisoformat, default=date(2017, 1, 1))
    backfill.add_argument("--end", type=date.fromisoformat, help="bawaan: hari ini")
    backfill.set_defaults(run=_backfill)
    commands.add_parser("daily", help="tarik ulang harga terbaru").set_defaults(run=_daily)
    commands.add_parser("spikes", help="hitung ulang seluruh lonjakan").set_defaults(run=_spikes)
    args = parser.parse_args(argv)
    try:
        args.run(config.load_settings(), args)
    except KNOWN_PROBLEMS as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
