import pytest

from database.db import Database


@pytest.fixture(scope="session")
def historical_session():
    dates = Database().get_existing_price_dates()
    assert len(dates) >= 2
    return dates[-2]
