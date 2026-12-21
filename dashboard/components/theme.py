"""
Institutional Pitch Black & Institutional Light Design System
NorthFlow - Quantitative Industry Intelligence Terminal
Phase 71.3: Institutional Light Theme Polish, Comprehensive Dropdown/Control Styling & Theme Engine.
"""

from pathlib import Path
import streamlit as st
from typing import Dict, Any

THEME_TOKENS: Dict[str, Dict[str, str]] = {
    "dark": {
        "canvas": "#000000",
        "card_bg": "#000000",
        "card_bg_hover": "#191919",
        "card_border": "#303030",
        "card_border_hover": "#555555",
        "secondary_bg": "#000000",
        "header_bg": "#000000",
        "sidebar_bg": "#000000",
        "sidebar_border": "#303030",
        "text_primary": "#F8FAFC",
        "text_secondary": "#CBD5E1",
        "text_muted": "#94A3B8",
        "text_dim": "#64748B",
        "accent": "#47c6ab",
        "accent_cyan": "#0891B2",
        "accent_muted": "rgba(180, 180, 180, 0.12)",
        "positive": "#10B981",
        "positive_bg": "rgba(16, 185, 129, 0.12)",
        "positive_border": "rgba(16, 185, 129, 0.30)",
        "negative": "#EF4444",
        "negative_bg": "rgba(239, 68, 68, 0.12)",
        "negative_border": "rgba(239, 68, 68, 0.30)",
        "warning": "#F59E0B",
        "warning_bg": "rgba(245, 158, 11, 0.12)",
        "warning_border": "rgba(245, 158, 11, 0.30)",
        "rank_bg": "rgba(180, 180, 180, 0.08)",
        "rank_border": "rgba(180, 180, 180, 0.25)",
        "rank_text": "#A5DABB",
        "input_bg": "#000000",
        "input_border": "#303030",
        "input_text": "#F8FAFC",
        "button_bg": "#000000",
        "button_border": "#303030",
        "button_text": "#F8FAFC",
        "table_bg": "#000000",
        "table_border": "#303030"
    },
    "light": {
        "canvas": "#F6F8FB",
        "card_bg": "#FFFFFF",
        "card_bg_hover": "#F1F5F9",
        "card_border": "#dbe2eb",
        "card_border_hover": "#CBD5E1",
        "secondary_bg": "#F8FAFC",
        "header_bg": "rgba(246, 248, 251, 0.96)",
        "sidebar_bg": "#FFFFFF",
        "sidebar_border": "#dbe2eb",
        "text_primary": "#0F172A",
        "text_secondary": "#475569",
        "text_muted": "#64748B",
        "text_dim": "#94A3B8",
        "accent": "#4246bd",
        "accent_cyan": "#0891B2",
        "accent_muted": "rgba(40, 104, 77, 0.08)",
        "positive": "#059669",
        "positive_bg": "rgba(5, 150, 105, 0.08)",
        "positive_border": "rgba(5, 150, 105, 0.25)",
        "negative": "#DC2626",
        "negative_bg": "rgba(220, 38, 38, 0.08)",
        "negative_border": "rgba(220, 38, 38, 0.25)",
        "warning": "#D97706",
        "warning_bg": "rgba(217, 119, 6, 0.08)",
        "warning_border": "rgba(217, 119, 6, 0.25)",
        "rank_bg": "rgba(40, 104, 77, 0.08)",
        "rank_border": "rgba(40, 104, 77, 0.20)",
        "rank_text": "#4246bd",
        "input_bg": "#FFFFFF",
        "input_border": "#CBD5E1",
        "input_text": "#0F172A",
        "button_bg": "#FFFFFF",
        "button_border": "#dbe2eb",
        "button_text": "#0F172A",
        "table_bg": "#FFFFFF",
        "table_border": "#dbe2eb"
    }
}

def get_theme_mode() -> str:
    """Returns the active theme mode ('dark' or 'light'). Default is 'dark'."""
    return st.session_state.get("theme_mode", "dark")

def set_theme_mode(mode: str):
    """Sets the active theme mode in session state."""
    if mode in ["dark", "light"]:
        st.session_state["theme_mode"] = mode

def get_theme_tokens() -> Dict[str, str]:
    """Returns the design tokens for the currently active theme."""
    mode = get_theme_mode()
    return THEME_TOKENS.get(mode, THEME_TOKENS["dark"])

def apply_terminal_theme():
    """Injects high-end NorthFlow institutional styling based on the active theme mode."""
    mode = get_theme_mode()
    t = get_theme_tokens()

    custom_css = f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700;800&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

    /* Global App Canvas */
    .stApp {{
        background-color: {t['canvas']} !important;
        color: {t['text_primary']} !important;
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
    }}

    /* Sidebar Navigation Rail (280-320px Width) */
    section[data-testid="stSidebar"][aria-expanded="true"] {{
        width: 300px !important;
        min-width: 280px !important;
        max-width: 320px !important;
        background-color: {t['sidebar_bg']} !important;
        border-right: 1px solid {t['sidebar_border']} !important;
    }}
    section[data-testid="stSidebar"] > div {{
        background-color: {t['sidebar_bg']} !important;
        padding-top: 0.75rem !important;
        padding-left: 0.85rem !important;
        padding-right: 0.85rem !important;
    }}

    header[data-testid="stHeader"] {{
        background-color: {t['header_bg']} !important;
        backdrop-filter: blur(10px) !important;
    }}

    .block-container {{
        padding-top: 3.8rem !important;
        padding-bottom: 3rem !important;
        padding-left: 1.5rem !important;
        padding-right: 1.5rem !important;
        max-width: 100% !important;
        background-color: {t['canvas']} !important;
    }}

    /* Universal Streamlit Selectbox / Dropdown Overrides */
    div[data-baseweb="select"] > div {{
        background-color: {t['input_bg']} !important;
        border: 1px solid {t['input_border']} !important;
        border-radius: 6px !important;
        color: {t['input_text']} !important;
        font-size: 0.82rem !important;
        min-height: 36px !important;
    }}
    div[data-baseweb="select"] span, div[data-baseweb="select"] div {{
        color: {t['input_text']} !important;
        font-size: 0.82rem !important;
    }}
    div[data-baseweb="select"] svg {{
        fill: {t['text_muted']} !important;
    }}

    /* Dropdown Popover & Listbox Menu */
    div[data-baseweb="popover"], div[data-baseweb="popover"] > div, ul[role="listbox"] {{
        background-color: {t['input_bg']} !important;
        border: 1px solid {t['input_border']} !important;
        border-radius: 6px !important;
        color: {t['input_text']} !important;
    }}
    li[role="option"] {{
        background-color: {t['input_bg']} !important;
        color: {t['input_text']} !important;
        font-size: 0.82rem !important;
        padding: 6px 12px !important;
    }}
    li[role="option"]:hover, li[role="option"][aria-selected="true"] {{
        background-color: {t['secondary_bg']} !important;
        color: {t['accent']} !important;
        font-weight: 600 !important;
    }}

    /* Inputs & Textboxes */
    div[data-baseweb="input"] > div, div[data-baseweb="input"] input {{
        background-color: {t['input_bg']} !important;
        border-color: {t['input_border']} !important;
        color: {t['input_text']} !important;
        font-size: 0.82rem !important;
        border-radius: 6px !important;
    }}
    div[data-baseweb="input"] input::placeholder {{
        color: {t['text_dim']} !important;
    }}

    /* Number Inputs */
    div[data-testid="stNumberInput"] input {{
        background-color: {t['input_bg']} !important;
        border: 1px solid {t['input_border']} !important;
        color: {t['input_text']} !important;
        font-size: 0.82rem !important;
        border-radius: 6px !important;
    }}

    /* Standard Buttons */
    .stButton > button {{
        background-color: {t['button_bg']} !important;
        border: 1px solid {t['button_border']} !important;
        color: {t['button_text']} !important;
        font-family: 'Plus Jakarta Sans', sans-serif !important;
        font-size: 0.80rem !important;
        font-weight: 600 !important;
        border-radius: 6px !important;
        padding: 4px 10px !important;
        transition: all 0.12s ease-in-out !important;
    }}
    .stButton > button:hover {{
        border-color: {t['accent']} !important;
        color: {t['accent']} !important;
        background-color: {t['secondary_bg']} !important;
    }}
    .stButton > button[kind="primary"] {{
        background-color: {t['accent']} !important;
        color: {t['canvas']} !important;
        border-color: {t['accent']} !important;
    }}

    section[data-testid="stSidebar"] .stButton > button {{
        justify-content: flex-start; padding-left: .85rem; min-height: 2.45rem;
    }}
    section[data-testid="stSidebar"] .stButton > button[kind="secondary"] {{
        background: transparent !important; border-color: transparent !important;
    }}
    /* Radio Group (Clean Segmented / Pill View) */
    div[data-testid="stRadio"] div[role="radiogroup"] {{
        gap: 4px !important;
    }}
    div[data-testid="stRadio"] div[role="radiogroup"] > label {{
        background: {t['card_bg']} !important;
        border: 1px solid {t['card_border']} !important;
        border-radius: 6px !important;
        padding: 4px 10px !important;
        color: {t['text_secondary']} !important;
        font-size: 0.80rem !important;
        font-weight: 600 !important;
        cursor: pointer !important;
    }}
    div[data-testid="stRadio"] div[role="radiogroup"] > label:has(input:checked) {{
        background: {t['accent_muted']} !important;
        border-color: {t['accent']} !important;
        color: {t['accent']} !important;
    }}

    /* Dataframe Container */
    div[data-testid="stDataFrame"] {{
        border: 1px solid {t['card_border']} !important;
        border-radius: 6px !important;
        background-color: {t['card_bg']} !important;
    }}

    /* Sliders */
    div[data-testid="stSlider"] div[data-baseweb="slider"] div {{
        color: {t['text_primary']} !important;
    }}

    /* Analytical Card Architecture */
    .analytical-card {{
        background: {t['card_bg']};
        border: 1px solid {t['card_border']};
        border-radius: 8px;
        padding: 10px 14px;
        margin-bottom: 10px;
        transition: all 0.15s ease-in-out;
        box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
    }}
    .analytical-card:hover {{
        border-color: {t['card_border_hover']};
        box-shadow: 0 3px 6px rgba(0, 0, 0, 0.06);
    }}
    .rank-circle {{
        width: 24px;
        height: 24px;
        border-radius: 50%;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        font-size: 0.65rem;
        font-weight: 800;
        font-family: 'JetBrains Mono', monospace;
        background: {t['rank_bg']};
        color: {t['rank_text']};
        border: 1px solid {t['rank_border']};
        flex-shrink: 0;
    }}
    .rank-circle-top1 {{
        background: rgba(245, 158, 11, 0.15);
        color: #F59E0B;
        border: 1px solid rgba(245, 158, 11, 0.40);
    }}
    .rank-circle-top3 {{
        background: {t['rank_bg']};
        color: {t['rank_text']};
        border: 1px solid {t['rank_border']};
    }}
    .card-metric-col {{
        display: flex;
        flex-direction: column;
        gap: 1px;
    }}
    .card-metric-label {{
        font-size: 0.58rem;
        font-weight: 700;
        color: {t['text_muted']};
        text-transform: uppercase;
        letter-spacing: 0.06em;
        font-family: 'JetBrains Mono', monospace;
    }}
    .card-metric-value {{
        font-size: 0.85rem;
        font-weight: 700;
        color: {t['text_primary']};
        font-family: 'JetBrains Mono', monospace;
        letter-spacing: -0.01em;
    }}
    .badge-pill {{
        display: inline-flex;
        align-items: center;
        gap: 4px;
        padding: 2px 7px;
        border-radius: 4px;
        font-size: 0.65rem;
        font-weight: 800;
        letter-spacing: 0.03em;
        text-transform: uppercase;
        font-family: 'JetBrains Mono', monospace;
    }}
    .badge-strong-buy {{
        background: {t['positive_bg']};
        color: {t['positive']};
        border: 1px solid {t['positive_border']};
    }}
    .badge-buy {{
        background: {t['positive_bg']};
        color: {t['positive']};
        border: 1px solid {t['positive_border']};
    }}
    .badge-watch {{
        background: {t['warning_bg']};
        color: {t['warning']};
        border: 1px solid {t['warning_border']};
    }}
    .badge-neutral {{
        background: {t['secondary_bg']};
        color: {t['text_muted']};
        border: 1px solid {t['card_border']};
    }}
    .badge-reduce {{
        background: {t['negative_bg']};
        color: {t['negative']};
        border: 1px solid {t['negative_border']};
    }}
    .badge-avoid {{
        background: {t['negative_bg']};
        color: {t['negative']};
        border: 1px solid {t['negative_border']};
    }}

    /* Responsive Breakpoints & Universal Device Optimization */
    /* 1. Universal Base Adjustments */
    html, body {{
        -webkit-text-size-adjust: 100%;
        text-size-adjust: 100%;
        touch-action: manipulation;
    }}
    
    /* 2. Mobile Phones (Android, iPhone, iOS Safari: <= 600px) */
    @media (max-width: 600px) {{
        section[data-testid="stSidebar"][aria-expanded="true"] {{
            width: min(300px, 88vw) !important;
            min-width: min(280px, 88vw) !important;
        }}
        .block-container {{
            padding-left: 0.5rem !important;
            padding-right: 0.5rem !important;
            padding-top: calc(3.8rem + env(safe-area-inset-top)) !important;
            padding-bottom: max(env(safe-area-inset-bottom), 1.5rem) !important;
            overflow-x: auto !important;
        }}
        /* Responsive Streamlit column stack on mobile */
        [data-testid="column"] {{
            min-width: 100% !important;
            flex: 1 1 100% !important;
            margin-bottom: 6px !important;
        }}
        /* Two-mode radio tabs on mobile */
        div[data-testid="stRadio"] div[role="radiogroup"] {{
            flex-direction: column !important;
            width: 100% !important;
        }}
        div[data-testid="stRadio"] div[role="radiogroup"] > label {{
            min-height: 42px !important;
            padding: 8px 12px !important;
            font-size: 0.85rem !important;
            display: flex !important;
            align-items: center !important;
            justify-content: center !important;
            width: 100% !important;
            box-sizing: border-box !important;
        }}
        /* Analytical card metrics 2x2 grid on mobile */
        .card-metric-grid {{
            grid-template-columns: 1fr 1fr !important;
            gap: 8px 10px !important;
            padding: 8px 10px !important;
        }}
        .card-sparkline-col {{
            display: none !important;
        }}
        .analytical-card {{
            padding: 10px 12px !important;
            margin-bottom: 10px !important;
        }}
        .card-metric-label {{
            font-size: 0.62rem !important;
        }}
        .card-metric-value {{
            font-size: 0.92rem !important;
        }}
        .stButton > button {{
            min-height: 42px !important;
            padding: 8px 14px !important;
            font-size: 0.85rem !important;
            width: 100% !important;
        }}
        div[data-testid="stDataFrame"] {{
            overflow-x: auto !important;
            -webkit-overflow-scrolling: touch !important;
            font-size: 0.80rem !important;
        }}
    }}

    /* 3. Tablets & Phablets (601px - 860px) */
    @media (min-width: 601px) and (max-width: 860px) {{
        section[data-testid="stSidebar"][aria-expanded="true"] {{
            width: min(300px, 88vw) !important;
            min-width: min(280px, 88vw) !important;
        }}
        .block-container {{
            padding-left: 1rem !important;
            padding-right: 1rem !important;
            overflow-x: auto !important;
        }}
        .analytical-card {{
            padding: 10px 12px !important;
        }}
        .stButton > button {{
            min-height: 38px !important;
        }}
    }}

    /* 4. Laptops & Standard Desktops (769px - 1440px) */
    @media (min-width: 861px) and (max-width: 1440px) {{
        .block-container {{
            max-width: 96% !important;
            padding-left: 1.5rem !important;
            padding-right: 1.5rem !important;
        }}
    }}

    /* 5. Ultra-wide & 4K TVs / Large Displays (>= 1441px) */
    @media (min-width: 1441px) {{
        .block-container {{
            max-width: 1600px !important;
            margin: 0 auto !important;
            padding-left: 2rem !important;
            padding-right: 2rem !important;
        }}
        .analytical-card {{
            padding: 14px 18px !important;
        }}
    }}
    @media (min-width: 861px) {{
        section[data-testid="stSidebar"][aria-expanded="true"] {{width:244px !important;min-width:244px !important;max-width:244px !important}}
        .block-container {{max-width:1600px !important;padding-inline:1rem !important}}
    }}
    section[data-testid="stSidebar"] .stButton > button[kind="primary"] {{
        background: {t['accent_muted']} !important; color:{t['accent']} !important;
        border:0 !important; border-left:3px solid {t['accent']} !important;border-radius:3px !important;
    }}
    .stApp {{
        --nf-tab:{'#5047de' if t['canvas'] == '#F6F8FB' else '#000000'}; --nf-panel:{t['card_bg']}; --nf-inset:{t['secondary_bg']}; --nf-rule:{t['card_border']};
        --nf-ink:{t['text_primary']}; --nf-muted:{t['text_muted']}; --nf-accent:{t['accent']};
        --nf-up:{t['positive']}; --nf-down:{t['negative']};
    }}
    .nf-title {{display:flex;align-items:center;justify-content:space-between;gap:1rem;flex-wrap:wrap;
        border-bottom:1px solid var(--nf-rule);padding:.3rem 0 .9rem;margin-bottom:.3rem}}
    .nf-title h1 {{font-size:clamp(1.45rem,2.3vw,2.15rem)!important;letter-spacing:-.05em;line-height:1.1;padding:0!important;margin:0}}
    .nf-title time {{font-size:.78rem;color:var(--nf-muted);font-variant-numeric:tabular-nums}}
    [data-testid="stMetric"] {{background:var(--nf-panel);border:1px solid var(--nf-rule);border-radius:12px;padding:.8rem 1rem}}
    [data-testid="stMetricValue"] {{letter-spacing:-.045em;font-variant-numeric:tabular-nums;font-size:clamp(1.25rem,2vw,1.85rem)}}
    [data-testid="stSidebar"] .stButton button {{justify-content:flex-start;text-align:left}}
    [data-testid="stButtonGroup"] {{flex-wrap:wrap;max-width:100%}}
    [data-testid="stAppViewContainer"] h3 {{font-size:clamp(1.05rem,1.5vw,1.35rem);letter-spacing:-.025em}}
    @media(max-width:700px) {{
      .nf-title {{gap:.25rem .75rem;padding:.3rem 0 .6rem}}
      .block-container {{padding-inline:.8rem!important}}
      [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [data-testid="stMetric"]) {{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(135px,100%),1fr));gap:.4rem}}
      [data-testid="stMetric"] {{padding:.55rem .7rem}}
    }}

    .nf-title{{background:linear-gradient(108deg,var(--nf-panel) 58%,var(--nf-inset));border:1px solid var(--nf-rule);border-radius:18px;padding:clamp(16px,2vw,30px)!important}}
    .nf-title time{{border-radius:999px;background:var(--nf-panel);border:1px solid var(--nf-rule);padding:5px 11px}}
    [data-testid="stMetric"]{{background:linear-gradient(140deg,var(--nf-panel) 60%,var(--nf-inset))!important;border-radius:16px!important;border-top:3px solid var(--nf-accent)!important}}
    [data-testid="stMetricLabel"]{{color:var(--nf-muted)!important;font-size:.78rem}}
    [data-testid="stPlotlyChart"]{{background:var(--nf-panel);border:1px solid var(--nf-rule);border-radius:16px;overflow:hidden;padding:6px}}
    [data-testid="stDataFrame"]{{border-radius:12px;overflow:hidden}}
    [data-testid="stSidebar"] [class*="st-key-navitem_"] button{{width:100%;border:0!important;border-radius:9px!important;padding:5px 12px!important;min-height:34px!important;background:transparent!important}}
    [data-testid="stSidebar"] [class*="st-key-navitem_"] button[kind="primary"]{{background:var(--nf-inset)!important;color:var(--nf-accent)!important;box-shadow:inset 3px 0 var(--nf-accent)}}
    [data-testid="stSidebar"] [class*="st-key-navitem_"] button:hover{{background:var(--nf-inset)!important}}
    .st-key-workspace_tabs button{{padding-inline:4px!important;min-width:0!important}}
    .st-key-workspace_tabs button p{{font-size:12px!important;white-space:nowrap}}
    .sector-result{{display:grid;grid-template-columns:minmax(140px,2fr) minmax(100px,1fr) 65px 74px;align-items:center;gap:clamp(8px,2vw,22px);color:var(--nf-ink);padding:3px 0}}
    .sector-result small,.sector-result strong,.sector-result b{{display:block}}
    .sector-result small{{color:var(--nf-muted);font:500 .72rem system-ui;margin-bottom:4px}}
    .sector-result strong{{font-size:1rem}}.sector-result b{{font-variant-numeric:tabular-nums}}
    .flow-pill{{width:fit-content;border-radius:999px;background:var(--nf-inset);border:1px solid var(--nf-rule);padding:3px 10px;font-size:.76rem;font-weight:600}}
    .sector-result meter{{display:block;width:60px;height:7px;accent-color:var(--nf-accent)}}
    .sector-result .gain{{color:var(--nf-up)}}.sector-result .loss{{color:var(--nf-down)}}
    [data-testid="stVerticalBlockBorderWrapper"]:has(.sector-result){{background:var(--nf-panel);border-color:var(--nf-rule);border-radius:14px}}
    @media(max-width:850px){{.sector-result{{grid-template-columns:1fr 1fr}}.nf-title{{padding:14px!important}}}}
    </style>
    """
    st.markdown(custom_css, unsafe_allow_html=True)
    st.html(Path(__file__).resolve().parents[1] / "assets" / "terminal.css")

# Backward compatibility alias
apply_institutional_theme = apply_terminal_theme
