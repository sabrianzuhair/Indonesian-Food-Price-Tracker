"""Mengambil dan membaca harga dari PIHPS Nasional, Bank Indonesia."""
import json
import re
import time
from dataclasses import dataclass
from datetime import date, datetime

import requests

GRID_URL = "https://www.bi.go.id/hargapangan/WebSite/TabelHarga/GetGridDataKomoditas"
TRADITIONAL_MARKET = 1
DAILY_REPORT = 1
RETRY_DELAYS = (2, 4, 8)

NATIONAL_LEVEL, PROVINCE_LEVEL = 0, 1
LABEL_COLUMNS = {"no", "name", "level"}
EMPTY_CELLS = (None, "", "-", "0")
PRICE_PATTERN = re.compile(r"\d{1,3}(,\d{3})*")


class FetchError(Exception):
    """Situs BI tidak bisa dihubungi."""


class FormatError(Exception):
    """Jawaban BI tidak lagi berbentuk seperti yang dikenal."""


@dataclass(frozen=True)
class PriceRow:
    date: date
    province: str
    price: int


def fetch_grid(commodity_id: int, start: date, end: date) -> str:
    params = {
        "price_type_id": TRADITIONAL_MARKET,
        "comcat_id": f"com_{commodity_id}",
        "province_id": "",
        "regency_id": "",
        "showKota": "false",
        "showPasar": "false",
        "tipe_laporan": DAILY_REPORT,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
    }
    for delay in (*RETRY_DELAYS, None):
        try:
            response = requests.get(
                GRID_URL, params=params, headers={"User-Agent": "pangan-etl/1.0"}, timeout=60
            )
            response.raise_for_status()
            return response.text
        except requests.RequestException as error:
            if delay is None:
                raise FetchError(
                    f"Gagal mengambil komoditas {commodity_id}, {start} s.d. {end}: {error}"
                ) from error
            time.sleep(delay)


def parse_grid(text: str) -> list[PriceRow]:
    """Mengubah tabel BI (satu kolom per tanggal) menjadi satu baris per harga."""
    try:
        table = json.loads(text)["data"]
        rows = []
        for line in table:
            if line["level"] == NATIONAL_LEVEL:
                continue
            if line["level"] != PROVINCE_LEVEL:
                raise FormatError(f"Tingkat wilayah tidak dikenal: {line['level']!r}")
            province = line["name"].strip()
            for column, cell in line.items():
                if column in LABEL_COLUMNS:
                    continue
                day = datetime.strptime(column, "%d/%m/%Y").date()
                if cell not in EMPTY_CELLS:
                    rows.append(PriceRow(day, province, _parse_price(cell)))
        return rows
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise FormatError(f"Format jawaban BI berubah: {error!r}. Awal jawaban: {text[:80]!r}") from error


def _parse_price(cell: str) -> int:
    price = int(cell.replace(",", "")) if PRICE_PATTERN.fullmatch(cell) else 0
    if price == 0:
        raise ValueError(f"harga tidak dikenal {cell!r}")
    return price
