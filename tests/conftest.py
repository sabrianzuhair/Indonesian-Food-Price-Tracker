from dataclasses import replace

import pytest

from pangan import config, db


@pytest.fixture(scope="session")
def settings():
    return replace(config.load_settings(), database="pangan_test")


@pytest.fixture(scope="session")
def _schema(settings):
    assert settings.database.endswith("_test")
    db.create_database(settings)
    connection = db.connect(settings)
    db.init_schema(connection)
    connection.close()


@pytest.fixture
def conn(settings, _schema):
    connection = db.connect(settings)
    cursor = connection.cursor()
    for table in ("fact_spike", "suspect_price", "fact_price", "etl_run"):
        cursor.execute(f"DELETE FROM {table}")
    connection.commit()
    yield connection
    connection.close()
