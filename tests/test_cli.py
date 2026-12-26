from dataclasses import astuple
from datetime import date

import mysql.connector
import pytest

from pangan import __main__ as cli


@pytest.fixture
def cli_env(settings, monkeypatch):
    names = ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME")
    for name, value in zip(names, astuple(settings)):
        monkeypatch.setenv(name, str(value))


def test_init_reports_reference_counts(cli_env, capsys):
    assert cli.main(["init"]) == 0
    assert "34 provinsi, 21 komoditas siap" in capsys.readouterr().out


def test_database_problem_is_one_clear_line(cli_env, monkeypatch, capsys):
    monkeypatch.setenv("DB_PORT", "1")
    assert cli.main(["init"]) == 1
    error = capsys.readouterr().err
    assert "Laragon" in error and "Traceback" not in error


def test_daily_before_backfill_explains_what_to_do(cli_env, conn, capsys):
    assert cli.main(["daily"]) == 1
    assert "python -m pangan backfill" in capsys.readouterr().err


def test_daily_reports_saved_rows(cli_env, conn, monkeypatch, capsys):
    monkeypatch.setattr(cli.pipeline, "run_daily", lambda conn, today: 1234)
    assert cli.main(["daily"]) == 0
    assert "1.234 harga" in capsys.readouterr().out


def test_backfill_passes_dates(cli_env, conn, monkeypatch, capsys):
    seen = []
    monkeypatch.setattr(cli.pipeline, "run_backfill", lambda conn, start, end: seen.append((start, end)) or 0)
    assert cli.main(["backfill", "--start", "2025-01-01", "--end", "2025-03-31"]) == 0
    assert seen == [(date(2025, 1, 1), date(2025, 3, 31))]


def test_lost_connection_is_one_clear_line(cli_env, conn, monkeypatch, capsys):
    def lost(conn, today):
        raise mysql.connector.OperationalError("Lost connection")

    monkeypatch.setattr(cli.pipeline, "run_daily", lost)
    assert cli.main(["daily"]) == 1
    assert "Lost connection" in capsys.readouterr().err


def test_spikes_command_recomputes_everything(cli_env, conn, monkeypatch, capsys):
    seen = []
    monkeypatch.setattr(cli.analysis, "refresh_spikes", lambda conn, ids: seen.extend(ids))
    assert cli.main(["spikes"]) == 0
    assert seen == list(range(1, 22))
