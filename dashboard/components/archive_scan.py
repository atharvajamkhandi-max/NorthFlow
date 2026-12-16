"""Historical EMA screening with a date-specific price universe."""
import pandas as pd
import streamlit as st

from dashboard.components.technical_history import PERIODS, ema_snapshot, prices, technical_detail


def render_archive_scan(end, universe):
    sessions = prices().index
    dates = sessions[sessions <= pd.Timestamp(end)].strftime("%Y-%m-%d").tolist()
    if not dates:
        st.info("No repository price sessions are available through this date.")
        return
    day, length, position = st.columns([2, 1, 1])
    date = day.selectbox("Price session", dates[::-1], key="archive_date")
    period = length.selectbox("EMA period", PERIODS, index=1, key="archive_period")
    side = position.radio("Close relative to EMA", ["Above", "Below"], horizontal=True)
    rows = ema_snapshot(date, period)
    if universe["is_filtered"]:
        rows = rows.loc[rows.index.isin(universe["eligible_symbols"])]
        st.caption(f"Universe membership uses the sidebar session, {end}. Prices and indicators use {date}.")
    else:
        st.caption("Universe includes the symbols present in the price archive on the chosen session.")
    covered = len(rows)
    rows = rows[rows["Distance %"] > 0] if side == "Above" else rows[rows["Distance %"] < 0]
    rows = rows.sort_values("Distance %", ascending=side == "Below")
    st.caption(f"{len(rows):,} matches · {covered:,} stocks with {period} or more observations")
    if rows.empty:
        st.info("No matches. Choose another period or an earlier archived session.")
        return
    table = rows.rename_axis("Symbol").reset_index()
    event = st.dataframe(table, hide_index=True, on_select="rerun", selection_mode="single-row",
                         key=f"historical_scan_{date}_{period}_{side}",
                         column_config={c: st.column_config.NumberColumn(format="%.2f") for c in rows.columns})
    indices = event.selection.rows
    if indices and indices[0] < len(table):
        symbol = table.iloc[indices[0]].Symbol
        st.subheader(symbol)
        technical_detail(symbol, date, "archive_inspect")
    else:
        st.caption("Select a row to inspect its historical EMAs, RSI and MACD.")
