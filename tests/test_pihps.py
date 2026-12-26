from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests

from pangan import pihps
from pangan.pihps import FetchError, FormatError, PriceRow, parse_grid

FIXTURE = Path(__file__).parent / "fixtures" / "rawit_2026-12-14_2026-12-25.json"


@pytest.fixture
def sample():
    return FIXTURE.read_text(encoding="utf-8")


def test_reads_real_prices(sample):
    assert PriceRow(date(2026, 12, 14), "Sumatera Utara", 60650) in parse_grid(sample)


def test_skips_empty_cells_and_national_row(sample):
    rows = parse_grid(sample)
    assert len([r for r in rows if r.date == date(2026, 12, 24)]) == 8
    assert "Semua Provinsi" not in {r.province for r in rows}


def test_holiday_with_no_data():
    assert parse_grid('{"data":[]}') == []


@pytest.mark.parametrize("empty", ['"-"', '""', "null", '"0"'])  # "0" muncul di data 2017
def test_known_empty_markers(empty):
    assert parse_grid('{"data":[{"name":"Bali","level":1,"14/12/2026":%s}]}' % empty) == []


@pytest.mark.parametrize("bad", [
    "<html>Pemeliharaan</html>",
    "[]",
    '{"rows":[]}',
    '{"data":[{"level":1,"14/12/2026":"10,000"}]}',
    '{"data":[{"name":"Bali","level":2,"14/12/2026":"10,000"}]}',
    '{"data":[{"name":"Bali","level":1,"14/12/2026":"abc"}]}',
    '{"data":[{"name":"Bali","level":1,"14/12/2026":"0,000"}]}',
    '{"data":[{"name":"Bali","level":1,"14/12/2026":"10,00"}]}',
    '{"data":[{"name":"Bali","level":1,"2026-12-14":"10,000"}]}',
])
def test_changed_format_stops(bad):
    with pytest.raises(FormatError):
        parse_grid(bad)


class FakeResponse:
    def __init__(self, status, text=""):
        self.status_code, self.text = status, text

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


@pytest.fixture
def network(monkeypatch):
    """Mengganti jaringan dan jeda; mencatat permintaan serta lama jeda."""
    log = SimpleNamespace(responses=[], calls=[], sleeps=[])

    def get(url, **kwargs):
        log.calls.append((url, kwargs))
        return log.responses.pop(0)

    monkeypatch.setattr(pihps.requests, "get", get)
    monkeypatch.setattr(pihps.time, "sleep", log.sleeps.append)
    return log


def test_retries_then_fails(network):
    network.responses = [FakeResponse(500)] * 4
    with pytest.raises(FetchError, match="komoditas 16"):
        pihps.fetch_grid(16, date(2026, 12, 14), date(2026, 12, 25))
    assert network.sleeps == [2, 4, 8]


def test_recovers_after_one_failure(network):
    network.responses = [FakeResponse(503), FakeResponse(200, '{"data":[]}')]
    assert pihps.fetch_grid(16, date(2026, 12, 14), date(2026, 12, 25)) == '{"data":[]}'


def test_request_asks_for_province_prices_in_traditional_markets(network):
    network.responses = [FakeResponse(200, '{"data":[]}')]
    pihps.fetch_grid(16, date(2026, 12, 14), date(2026, 12, 25))
    url, kwargs = network.calls[0]
    assert url == "https://www.bi.go.id/hargapangan/WebSite/TabelHarga/GetGridDataKomoditas"
    assert kwargs["params"] == {
        "price_type_id": 1, "comcat_id": "com_16", "province_id": "", "regency_id": "",
        "showKota": "false", "showPasar": "false", "tipe_laporan": 1,
        "start_date": "2026-12-14", "end_date": "2026-12-25",
    }
    assert kwargs["headers"] == {"User-Agent": "pangan-etl/1.0"}
