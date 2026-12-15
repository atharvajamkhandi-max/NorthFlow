from streamlit.testing.v1 import AppTest


def _calendar_app():
    from dashboard.components.trading_calendar import render_trading_session_calendar

    render_trading_session_calendar()


def test_dropdown_and_quick_navigation_share_a_session():
    app = AppTest.from_function(_calendar_app).run()
    picker = app.selectbox(key="sb_session_select")
    latest = picker.value
    app.button(key="btn_first_sess").click().run()
    first = app.selectbox(key="sb_session_select").value
    assert first < latest
    assert app.button(key="btn_prev_sess").disabled
    app.button(key="btn_next_sess").click().run()
    second = app.selectbox(key="sb_session_select").value
    assert first < second < latest
    app.selectbox(key="sb_session_select").set_value(latest).run()
    assert app.session_state["selected_trading_date"] == latest
    assert app.button(key="btn_next_sess").disabled
    app.button(key="btn_prev_sess").click().run()
    assert app.selectbox(key="sb_session_select").value < latest
    app.button(key="btn_latest_sess").click().run()
    assert app.selectbox(key="sb_session_select").value == latest
    assert not app.exception
