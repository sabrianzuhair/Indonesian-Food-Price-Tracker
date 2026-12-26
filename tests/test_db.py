from dataclasses import replace

import pytest

from helpers import count, scalar
from pangan import db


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
