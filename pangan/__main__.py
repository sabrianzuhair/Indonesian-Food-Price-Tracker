"""Perintah baris: python -m pangan init"""
import argparse
import sys

from pangan import config, db


def _init(settings: config.Settings) -> None:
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pangan", description="Pelacak harga pangan Indonesia")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="buat database dan data referensi").set_defaults(run=_init)
    args = parser.parse_args(argv)
    try:
        args.run(config.load_settings())
    except (config.ConfigError, db.DatabaseUnavailable) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
