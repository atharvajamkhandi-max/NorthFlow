"""Small additions to the daily snapshot, using North Flow's frozen scores."""

import pandas as pd


def sector_history(db, day, scorer=None):
    if scorer is None:
        from analytics.canonical_v3_2_service import get_canonical_sector_quant_score

        scorer = get_canonical_sector_quant_score
    sessions = db.execute(
        "SELECT DISTINCT date FROM daily_prices WHERE date<=? ORDER BY date DESC LIMIT 10",
        (day,),
    ).fetchall()
    history = {}
    for (session,) in reversed(sessions):
        scores, meta = scorer(session)
        # The service may substitute the latest day on sparse historical data.
        history[session] = {}
        if meta.get("selected_date") != session or scores.empty:
            continue
        for row in scores.itertuples():
            if pd.notna(row.current_strength):
                history[session][row.macro_sector.upper().strip()] = float(
                    row.current_strength
                )
    return history


def ipo_base(bars, day, listed):
    """Separate a developing range from the existing confirmed Launchpad rule."""
    if not listed or not 14 <= (pd.Timestamp(day) - pd.Timestamp(listed)).days <= 365:
        return None
    if len(bars) < 11 or bars.date.iloc[-1] != day or bars.date.iloc[0] < listed:
        return None
    base = bars.iloc[-11:-1]
    top, bottom = base.high.max(), base.low.min()
    if bottom <= 0 or top / bottom - 1 > 0.15:
        return None
    close = bars.close.iloc[-1]
    if close <= top:
        return "In base" if close >= bottom else None
    from analytics.setup_patterns import evaluate

    data = bars.set_index(pd.to_datetime(bars.date))
    signals = evaluate(data, listing_date=listed, latest_only=True, levels=False)
    if signals["IPO Launchpad"].iloc[-1]:
        return "IPO Launchpad"
    return None


def display_rows(db, rows):
    """Fill missing display classifications only, without changing model inputs."""
    lookup = {
        symbol: (sector, industry)
        for symbol, sector, industry in db.execute(
            "SELECT symbol, sector, industry FROM stock_classification_master_v3"
        )
    }
    for row in rows:
        pair = lookup.get(row["symbol"])
        if not pair:
            continue
        for key, value in zip(("macro_sector", "industry"), pair):
            if value and row.get(key) in (None, "", "Unclassified"):
                row[key] = value
    return rows
