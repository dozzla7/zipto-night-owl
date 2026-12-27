"""Comprehensive functional, Light/Dark theme, and section-navigation tests."""
import time
from streamlit.testing.v1 import AppTest
from src.nl_sql_chat import build_analytics_sqlite_conn, generate_sql_and_answer, STARTER_QUESTIONS


def test_chat():
    t0 = time.time()
    conn = build_analytics_sqlite_conn()
    print(f"SQLite built in {time.time() - t0:.2f}s")
    queries = STARTER_QUESTIONS + [
        "SELECT city, COUNT(*) AS n FROM orders_delivered WHERE since_launch = 1 GROUP BY city",
        "DELETE FROM orders_delivered",
    ]
    for i, q in enumerate(queries[:-1]):
        t1 = time.time()
        r = generate_sql_and_answer(q, conn)
        assert "error" not in r, f"Query failed: {q} -> {r}"
        assert len(r["df"]) > 0, f"Empty result for: {q}"
        print(f"  Q{i} ({q[:38]}): {len(r['df'])} rows in {time.time() - t1:.3f}s")
    blocked = generate_sql_and_answer(queries[-1], conn)
    assert "error" in blocked, "Expected non-SELECT query to be blocked"
    print(f"Chat tests passed ({len(queries)} cases).")


def test_streamlit_app():
    t0 = time.time()
    at = AppTest.from_file("app.py", default_timeout=60)
    at.run()
    assert not at.exception, f"Default Light load raised exceptions: {at.exception}"

    # Toggle Dark Mode ON
    at.toggle[0].set_value(True).run()
    assert not at.exception, f"Dark mode toggle ON raised exceptions: {at.exception}"

    # Switch Waterfall slice radio[1] in Dark Mode (radio[0] is section nav)
    at.radio[1].set_value("Day (04\u201324 IST)").run()
    assert not at.exception, f"Day waterfall slice raised exceptions: {at.exception}"
    at.radio[1].set_value("Filtered Slice").run()
    assert not at.exception, f"Filtered waterfall slice raised exceptions: {at.exception}"

    # Visit all 4 sections via radio[0] in Dark Mode
    for tab_label in [
        "02 \u00b7 Experiment & Novelty",
        "03 \u00b7 Data Audit & 12 Questions",
        "04 \u00b7 Bonus Lab & Ask Data",
    ]:
        at.radio[0].set_value(tab_label).run()
        assert not at.exception, f"{tab_label} raised exceptions: {at.exception}"

    # Click Ask-the-Data button inside Section 04 and assert it STAYS on Section 04!
    at.button[0].click().run()
    assert not at.exception, f"Ask-the-Data button click raised exceptions: {at.exception}"
    assert at.radio[0].value == "04 \u00b7 Bonus Lab & Ask Data", "Tab reset after chat click!"

    # Back to Light Mode & Tab 01 filters
    at.toggle[0].set_value(False).run()
    at.radio[0].set_value("01 \u00b7 Overview & Unit Economics").run()
    at.selectbox[0].set_value("All 16 Weeks").run()
    at.selectbox[1].set_value("Night (00:00\u201304:00 IST)").run()
    at.selectbox[2].set_value("control").run()
    at.selectbox[1].set_value("04-06 Early AM (\u20b942 rider)").run()
    assert not at.exception, f"Filter sequence raised exceptions: {at.exception}"

    print(f"Streamlit AppTest (Light/Dark + all 4 sections + Ask-the-Data persistence) passed in {time.time() - t0:.2f}s with 0 exceptions!")


if __name__ == "__main__":
    test_chat()
    test_streamlit_app()
