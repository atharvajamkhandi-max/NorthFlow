from datetime import date
from unittest.mock import patch

from scripts.reconcile_upstox_day import audit_instrument, select_sample

DAY = date(2026, 12, 18)
ROW = dict(ISIN="INE002A01018", TckrSymb="RELIANCE", SctySrs="EQ",
           OpnPric="10", HghPric="10", LwPric="10", ClsPric="10", TtlTradgVol="20")


def test_flags_only_inconsistent_fields():
    response = b'{"status":"success","data":{"candles":[["2026-12-18T00:00:00+05:30",10,10,10,9.99,19,0]]}}'
    with patch("scripts.reconcile_upstox_day.get_bytes", return_value=response):
        result = audit_instrument(DAY, [ROW], None)
    assert (result["status"], result["fields"]) == ("different", "close,volume")


def test_previous_session_is_not_a_match():
    response = b'{"status":"success","data":{"candles":[["2026-12-17",10,10,10,10,20,0]]}}'
    with patch("scripts.reconcile_upstox_day.get_bytes", return_value=response):
        assert audit_instrument(DAY, [ROW], None)["status"] == "missing_candle"


def test_ambiguous_series_do_not_get_paired():
    assert audit_instrument(DAY, [ROW, ROW], None)["status"] == "ambiguous_nse_series"


def test_sampling_is_balanced_and_reproducible():
    bars = {str(i): [{"TtlTrfVal": str(i)}] for i in range(20)}
    sample = select_sample(bars, 8, DAY)
    assert sum(int(key) < 10 for key in sample) == 4
    assert sample == select_sample(bars, 8, DAY)
