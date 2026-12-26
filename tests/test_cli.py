from dataclasses import astuple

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
