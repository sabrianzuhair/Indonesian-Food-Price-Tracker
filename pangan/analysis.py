"""Menghitung ulang lonjakan harga. Aturannya ada di sql/spikes.sql."""
from typing import Iterable

from pangan import db


def refresh_spikes(conn, commodity_ids: Iterable[int]) -> None:
    """Menghitung ulang seluruh riwayat komoditas. Pemanggil yang melakukan commit."""
    cursor = conn.cursor()
    for commodity_id in commodity_ids:
        db.run_sql_file(cursor, "spikes.sql", {"commodity_id": commodity_id})
    cursor.close()
