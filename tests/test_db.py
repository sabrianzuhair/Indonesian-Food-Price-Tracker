from dataclasses import replace
from datetime import date

import pytest

from helpers import count, scalar
from pangan import db
from pangan.pihps import PriceRow


def test_init_is_repeatable(conn):
    db.init_schema(conn)
    assert count(conn, "dim_province") == 34
    assert count(conn, "dim_commodity") == 21


def test_calendar_covers_history(conn):
    assert scalar(conn, "SELECT MIN(date) FROM dim_date").isoformat() == "2017-01-01"
    assert scalar(conn, "SELECT MAX(date) FROM dim_date").isoformat() == "2030-12-31"
    row = "SELECT CONCAT(weekday, ' ', month_name, ' ', year) FROM dim_date WHERE date='2026-12-24'"
    assert scalar(conn, row) == "Kamis Desember 2026"


def test_cooking_oil_is_in_litres(conn):
    assert scalar(conn, "SELECT COUNT(*) FROM dim_commodity WHERE unit='liter'") == 3


def test_connect_explains_when_mysql_is_off(settings):
    with pytest.raises(db.DatabaseUnavailable, match="Laragon"):
        db.connect(replace(settings, port=1))


def test_connect_explains_missing_database(settings):
    with pytest.raises(db.DatabaseUnavailable, match="init"):
        db.connect(replace(settings, database="pangan_tidak_ada_test"))


D = date(2026, 12, 23)


def test_saving_twice_keeps_one_row(conn):
    for _ in range(2):
        db.save_prices(conn, 16, [PriceRow(D, "Bali", 60000)])
    assert count(conn, "fact_price") == 1


def test_revised_price_replaces_old(conn):
    db.save_prices(conn, 16, [PriceRow(D, "Bali", 60000)])
    db.save_prices(conn, 16, [PriceRow(D, "Bali", 61000)])
    assert scalar(conn, "SELECT price FROM fact_price") == 61000


def test_empty_response_keeps_old_price(conn):
    db.save_prices(conn, 16, [PriceRow(D, "Bali", 60000)])
    assert db.save_prices(conn, 16, []) == db.SaveResult(0, set())
    assert count(conn, "fact_price") == 1


def test_new_province_does_not_block_others(conn):
    r = db.save_prices(conn, 16, [PriceRow(D, "Papua Selatan", 1000), PriceRow(D, "Bali", 60000)])
    assert (r.saved, r.unknown_provinces) == (1, {"Papua Selatan"})


def test_saving_leaves_commit_to_caller(conn):
    db.save_prices(conn, 16, [PriceRow(D, "Bali", 60000)])
    conn.rollback()
    assert count(conn, "fact_price") == 0


def test_latest_date_per_commodity(conn):
    db.save_prices(conn, 16, [PriceRow(D, "Bali", 1), PriceRow(date(2026, 12, 22), "Aceh", 1)])
    db.save_prices(conn, 3, [PriceRow(date(2026, 12, 1), "Bali", 1)])
    assert db.latest_dates(conn) == {16: D, 3: date(2026, 12, 1)}


def test_run_is_recorded(conn):
    run_id = db.start_run(conn, "daily")
    assert scalar(conn, "SELECT status FROM etl_run") == "berjalan"
    db.finish_run(conn, run_id, "peringatan", 12, "Papua Selatan")
    row = "SELECT CONCAT_WS('|', mode, status, rows_saved, message, finished_at IS NOT NULL) FROM etl_run"
    assert scalar(conn, row) == "daily|peringatan|12|Papua Selatan|1"


def test_run_record_survives_rollback(conn):
    run_id = db.start_run(conn, "daily")
    conn.rollback()
    db.finish_run(conn, run_id, "gagal", 0, "x")
    conn.rollback()
    assert scalar(conn, "SELECT status FROM etl_run") == "gagal"
