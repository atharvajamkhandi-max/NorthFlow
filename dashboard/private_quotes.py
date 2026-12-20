"""On-demand quote snapshots scoped to the current Streamlit session."""

import re
from datetime import datetime, timezone

import streamlit as st

from providers.upstox_quotes import fetch_quotes


def render_private_quotes():
    st.header("Private Upstox quotes")
    st.write("Fetch the latest reported equity prices with your personal analytics token.")
    with st.form("private_quotes_form"):
        token = st.text_input("Upstox analytics token", type="password",
                              autocomplete="off", key="private_quotes_token")
        identifiers = st.text_area("NSE equity ISINs, separated by commas",
                                   value="INE002A01018, INE009A01021")
        submitted = st.form_submit_button("Fetch quotes")
    if not submitted:
        return
    isins = list(dict.fromkeys(value.strip().upper() for value in identifiers.split(",")))
    if not token.strip():
        st.warning("Enter your personal analytics token.")
        return
    if len(isins) > 500 or any(not re.fullmatch(r"IN[A-Z0-9]{9}[0-9]", value) for value in isins):
        st.warning("Enter up to 500 valid Indian ISINs.")
        return
    try:
        quotes = fetch_quotes(["NSE_EQ|" + value for value in isins], access_token=token)
    except (RuntimeError, ValueError) as exc:
        st.error(str(exc))
        return
    st.caption("Snapshot retrieved at " + datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
               + ". Outside market hours, prices can refer to the previous session.")
    st.dataframe([{"Symbol": q["symbol"], "ISIN": key.split("|")[1],
                   "Last price": q["last_price"], "Previous close": q.get("cp"),
                   "Cumulative volume": q.get("volume"), "Last trade quantity": q.get("ltq")}
                  for key, q in quotes.items()], hide_index=True)
