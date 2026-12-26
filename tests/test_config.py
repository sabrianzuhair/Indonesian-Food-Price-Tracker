import pytest

from pangan import config


def test_missing_setting_is_named(monkeypatch, tmp_path):
    monkeypatch.delenv("DB_USER", raising=False)
    with pytest.raises(config.ConfigError, match="DB_USER"):
        config.load_settings(tmp_path / ".env")


def test_reads_env_file(monkeypatch, tmp_path):
    for name in ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME"):
        monkeypatch.delenv(name, raising=False)
    env = tmp_path / ".env"
    env.write_text("DB_HOST=h\nDB_PORT=3307\nDB_USER=u\nDB_PASSWORD=\nDB_NAME=n\n")
    assert config.load_settings(env) == config.Settings("h", 3307, "u", "", "n")
