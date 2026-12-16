"""Compact, responsive heading for analytical pages."""
from datetime import date
from html import escape
import streamlit as st


def render_topbar(latest_date: str, page_title: str = "Market overview"):
    raw = str(latest_date)
    try:
        session = date.fromisoformat(raw).strftime("%d %b %Y")
    except ValueError:
        session = raw
    st.html(f'<header class="nf-title"><h1>{escape(page_title)}</h1><time>{escape(session)}</time></header>')
