"""Shared detail for one hierarchy row."""
import streamlit as st


def render_group_profile(profile):
    fields={"current_strength":"Strength", "confidence_score":"Confidence","risk_score":"Risk"}
    for col,(key,label) in zip(st.columns(3), fields.items()):
        col.metric(label,f"{profile[key]:.0f} / 100",border=True)
    st.dataframe(profile.to_frame("Value").astype(str),height=320)
