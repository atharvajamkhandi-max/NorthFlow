"""Shared plot background and readable axes for both interface themes."""
import streamlit as st


def render_chart(fig, *, container=st, **options):
    ink = "#d9dfe2"
    fig.update_layout(paper_bgcolor="#080808", plot_bgcolor="#080808",
                      font_color=ink, legend_font_color=ink, title_font_color=ink,
                      legend_bgcolor="#080808", hoverlabel_bgcolor="#202020",
                      hoverlabel_font_color=ink)
    axes = dict(gridcolor="#252525", zerolinecolor="#444444", tickfont_color=ink,
                title_font_color=ink, linecolor="#444444")
    fig.update_xaxes(**axes)
    fig.update_yaxes(**axes)
    return container.plotly_chart(fig, theme=None, **options)
