"""Exercise credential isolation and the private form through Streamlit's test runtime."""
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from providers.upstox_quotes import fetch_quotes


def test_explicit_empty_credential_cannot_use_server_token(monkeypatch):
    import pytest
    monkeypatch.setenv("UPSTOX_ANALYTICS_TOKEN", "server-only")
    with pytest.raises(RuntimeError):
        fetch_quotes(["NSE_EQ|INE002A01018"], access_token="")


def test_quote_result_belongs_only_to_requesting_session():
    source = "from dashboard.private_quotes import render_private_quotes\nrender_private_quotes()"
    first = AppTest.from_string(source).run()
    second = AppTest.from_string(source).run()
    key = "NSE_EQ|INE002A01018"
    with patch("dashboard.private_quotes.fetch_quotes",
               return_value={key: {"symbol": "NSE_EQ:RELIANCE", "last_price": 12.5}}) as fetch:
        second.button[0].click().run()
        fetch.assert_not_called()
        first.text_input[0].set_value("session-only")
        first.text_area[0].set_value("INE002A01018")
        first.button[0].click().run()
        fetch.assert_called_once_with([key], access_token="session-only")
    assert not first.exception and len(first.dataframe) == 1
    assert not second.dataframe
