import json
from datetime import date, timedelta

import pytest

from helpers import count, scalar
from pangan import db, pihps, pipeline
from pangan.pipeline import AlreadyRunning, NeedsBackfill, daily_start, quarters, run_backfill, run_daily

TODAY = date(2026, 12, 26)
EMPTY = '{"data":[]}'


def answer(day, price="60,000", province="Bali"):
    line = {"no": "I", "name": province, "level": 1, day.strftime("%d/%m/%Y"): price}
    return json.dumps({"data": [line]})


def always(text):
    return lambda commodity_id, start, end: text


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(pipeline, "PAUSE_SECONDS", 0)


@pytest.fixture
def filled(conn):
    """Semua komoditas sudah punya satu harga pada 23 Desember."""
    for commodity_id in range(1, 22):
        db.save_prices(conn, commodity_id, [pihps.PriceRow(date(2026, 12, 23), "Bali", 50000)])
    conn.commit()
    return conn


def last_run(conn, column):
    return scalar(conn, f"SELECT {column} FROM etl_run ORDER BY run_id DESC LIMIT 1")


def test_daily_start():
    assert daily_start(date(2026, 12, 25), TODAY) == date(2026, 12, 12)
    assert daily_start(date(2026, 11, 2), TODAY) == date(2026, 11, 2)


def test_quarters_cover_range_without_overlap():
    assert quarters(date(2026, 11, 15), date(2027, 1, 5)) == [
        (date(2026, 11, 15), date(2026, 12, 31)), (date(2027, 1, 1), date(2027, 1, 5))]


def test_daily_twice_same_row_count(filled):
    fetch = always(answer(date(2026, 12, 24)))
    assert run_daily(filled, TODAY, fetch) == 21
    first = count(filled, "fact_price")
    run_daily(filled, TODAY, fetch)
    assert count(filled, "fact_price") == first == 42
    assert last_run(filled, "status") == "sukses"


def test_daily_catches_up_after_long_break(filled):
    asked = []

    def fetch(commodity_id, start, end):
        asked.append((commodity_id, start, end))
        return EMPTY

    run_daily(filled, date(2027, 2, 1), fetch)
    assert sorted(a[1:] for a in asked if a[0] == 16) == [
        (date(2026, 12, 23), date(2026, 12, 31)), (date(2027, 1, 1), date(2027, 2, 1))]


def test_one_bad_response_writes_nothing(filled):
    def fetch(commodity_id, start, end):
        return "<html>Pemeliharaan</html>" if commodity_id == 21 else answer(date(2026, 12, 24))

    with pytest.raises(pihps.FormatError):
        run_daily(filled, TODAY, fetch)
    assert count(filled, "fact_price") == 21
    assert last_run(filled, "status") == "gagal"
    assert "Pemeliharaan" in last_run(filled, "message")


def test_all_empty_is_success(filled):
    assert run_daily(filled, TODAY, always(EMPTY)) == 0
    assert last_run(filled, "status") == "sukses"
    assert last_run(filled, "rows_saved") == 0


def test_unknown_province_becomes_warning(filled):
    run_daily(filled, TODAY, always(answer(date(2026, 12, 24), province="Papua Selatan")))
    assert last_run(filled, "status") == "peringatan"
    assert "Papua Selatan" in last_run(filled, "message")


def test_second_run_is_refused(filled, settings):
    other = db.connect(settings)
    scalar(other, "SELECT GET_LOCK(%s, 0)", (pipeline.lock_name(other),))
    try:
        with pytest.raises(AlreadyRunning):
            run_daily(filled, TODAY, always(EMPTY))
    finally:
        other.close()


def test_lock_is_released_after_failure(filled):
    with pytest.raises(pihps.FormatError):
        run_daily(filled, TODAY, always("rusak"))
    assert run_daily(filled, TODAY, always(EMPTY)) == 0


def test_daily_without_history(conn):
    with pytest.raises(NeedsBackfill, match="backfill"):
        run_daily(conn, TODAY, always(EMPTY))


def test_backfill_resumes(conn, tmp_path):
    span = (date(2025, 1, 1), date(2025, 6, 30))
    asked, broken = [], True

    def fetch(commodity_id, start, end):
        if broken and commodity_id == 11:
            raise pihps.FetchError("putus")
        asked.append((commodity_id, start))
        return answer(start)

    with pytest.raises(pihps.FetchError):
        run_backfill(conn, *span, fetch, raw_dir=tmp_path, today=TODAY)
    assert count(conn, "fact_price") == 20
    assert last_run(conn, "rows_saved") == 20
    assert len(asked) < 42

    broken = False
    run_backfill(conn, *span, fetch, raw_dir=tmp_path, today=TODAY)
    assert count(conn, "fact_price") == 42
    assert len(asked) == len(set(asked)) == 42


def test_recent_quarter_is_always_fetched_again(conn, tmp_path):
    asked = []

    def fetch(commodity_id, start, end):
        asked.append(commodity_id)
        return answer(date(2026, 12, 24))

    for _ in range(2):
        run_backfill(conn, date(2026, 10, 1), TODAY, fetch, raw_dir=tmp_path, today=TODAY)
    assert len(asked) == 42


def test_revision_survives_a_later_backfill(conn, tmp_path):
    """Triwulan yang diambil saat masih bisa direvisi tidak boleh dibaca lagi dari file lama."""
    span = (date(2026, 10, 1), date(2026, 12, 31))
    price = "SELECT MAX(price) FROM fact_price WHERE date = '2026-12-24'"
    run_backfill(conn, *span, always(answer(date(2026, 12, 24))), raw_dir=tmp_path, today=date(2027, 1, 4))
    before = scalar(conn, price)
    revised = answer(date(2026, 12, 24), "66,000")
    run_backfill(conn, *span, always(revised), raw_dir=tmp_path, today=date(2027, 2, 1))
    assert before != 66_000
    assert scalar(conn, price) == 66_000


def test_damaged_raw_file_is_fetched_again(conn, tmp_path):
    span = (date(2025, 1, 1), date(2025, 3, 31))
    run_backfill(conn, *span, always(answer(date(2025, 1, 2))), raw_dir=tmp_path, today=TODAY)
    (tmp_path / "16" / "2025-01-01_2025-03-31.json").write_text('{"data":[', encoding="utf-8")
    run_backfill(conn, *span, always(answer(date(2025, 1, 3))), raw_dir=tmp_path, today=TODAY)
    assert scalar(conn, "SELECT COUNT(*) FROM fact_price WHERE date = '2025-01-03'") == 1


def test_daily_refreshes_spikes(filled):
    calm = [pihps.PriceRow(TODAY - timedelta(days=n), "Bali", 50000) for n in range(3, 100)]
    db.save_prices(filled, 16, calm)
    filled.commit()

    def fetch(commodity_id, start, end):
        return answer(date(2026, 12, 25)) if commodity_id == 16 else EMPTY

    run_daily(filled, TODAY, fetch)
    assert scalar(filled, "SELECT status FROM fact_spike WHERE date = '2026-12-25'") == "lonjakan"


def test_backfill_refreshes_spikes(conn, tmp_path):
    week = {"no": "I", "name": "Bali", "level": 1}
    week |= {f"{d:02}/01/2025": "50,000" for d in (1, 2, 3, 6, 7, 8, 9)}
    text = json.dumps({"data": [week]})
    run_backfill(conn, date(2025, 1, 1), date(2025, 3, 31), always(text), raw_dir=tmp_path, today=TODAY)
    assert count(conn, "fact_spike") == 21 * 2
