"""Fill missing reported delivery from exchange records matching the original price bar."""
import pandas as pd
import streamlit as st

from config.settings import DATA_DIR


@st.cache_data(show_spinner=False)
def exchange_delivery():
    return pd.read_parquet(DATA_DIR / "verified_delivery.parquet")


def with_reported_delivery(frame):
    if frame.empty or frame.delivery_percentage.notna().all():
        return frame
    keys = ["date", "symbol", "series", "close", "volume"]
    exchange = exchange_delivery().rename(columns={"delivery_percentage": "exchange_delivery"})
    combined = frame.merge(exchange, how="left", on=keys, validate="many_to_one")
    combined["delivery_percentage"] = combined.delivery_percentage.fillna(combined.pop("exchange_delivery"))
    return combined
