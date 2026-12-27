"""Comprehensive functional, Light/Dark theme, and section-navigation tests."""
import time
from streamlit.testing.v1 import AppTest


def test_streamlit_app():
    t0 = time.time()
    at = AppTest.from_file("../app.py", default_timeout=60)
    at.run()
    assert not at.exception, f"Default Dark load raised exceptions: {at.exception}"

    # Default is Dark Mode=True; toggle Light Mode ON, then back to Dark Mode
    at.toggle[0].set_value(False).run()
    assert not at.exception, f"Light mode toggle raised exceptions: {at.exception}"
    at.toggle[0].set_value(True).run()
    assert not at.exception, f"Dark mode toggle raised exceptions: {at.exception}"

    # Switch Performance chart radio[0], City/Store radio[1], and Unit Economics radio[2] in Dark Mode
    at.radio[0].set_value("Margin waterfall (M2)").run()
    assert not at.exception, f"Margin waterfall view raised exceptions: {at.exception}"
    at.radio[0].set_value("City night vs day").run()
    assert not at.exception, f"City night vs day view raised exceptions: {at.exception}"
    at.radio[0].set_value("Daily net GMV").run()
    assert not at.exception, f"Daily net GMV view raised exceptions: {at.exception}"

    at.radio[1].set_value("All 28 Stores").run()
    assert not at.exception, f"All 28 Stores table view raised exceptions: {at.exception}"
    at.radio[1].set_value("Cities (4)").run()
    assert not at.exception, f"Cities (4) table view raised exceptions: {at.exception}"

    at.radio[2].set_value("Break-even").run()
    assert not at.exception, f"Break-even panel raised exceptions: {at.exception}"
    at.radio[2].set_value("Margin steps").run()
    assert not at.exception, f"Margin steps panel raised exceptions: {at.exception}"

    # Visit Sections 2, 3, 4 via nav_btn_1, nav_btn_2, nav_btn_3 in Dark Mode
    for b_idx in [1, 2, 3]:
        at.button[b_idx].click().run()
        assert not at.exception, f"Nav button {b_idx} raised exceptions: {at.exception}"
    assert at.session_state["active_tab"] == "Bonus", f"Expected active_tab='Bonus', got {at.session_state['active_tab']}"

    # Back to Light Mode & Overview filters
    at.toggle[0].set_value(False).run()
    at.button[0].click().run()
    at.selectbox[0].set_value("All 16 Weeks").run()
    at.selectbox[1].set_value("Night (00:00\u201304:00 IST)").run()
    at.selectbox[2].set_value("control").run()
    at.selectbox[1].set_value("04-06 Early AM (\u20b942 rider)").run()
    assert not at.exception, f"Filter sequence raised exceptions: {at.exception}"

    print(f"Streamlit AppTest (Light/Dark + all 4 sections + filters) passed in {time.time() - t0:.2f}s with 0 exceptions!")


if __name__ == "__main__":
    test_streamlit_app()
