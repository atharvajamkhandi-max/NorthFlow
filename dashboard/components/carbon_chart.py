"""Shared plot background and readable axes for both interface themes."""
import streamlit as st
from dashboard.components.theme import get_theme_tokens


def render_chart(fig, *, container=st, **options):
    palette = get_theme_tokens()
    ink = palette["text_secondary"]
    surface = palette["card_bg"]
    fig.update_layout(paper_bgcolor=surface, plot_bgcolor=surface,
                      font_color=ink, legend_font_color=ink, title_font_color=ink,
                      legend_bgcolor=surface, hoverlabel_bgcolor=palette["secondary_bg"],
                      hoverlabel_font_color=ink)
    axes = dict(gridcolor=palette["table_border"], zerolinecolor=palette["card_border"], tickfont_color=ink,
                title_font_color=ink, linecolor=palette["card_border"])
    fig.update_xaxes(**axes)
    fig.update_yaxes(**axes)
    return container.plotly_chart(fig, theme=None, **options)
