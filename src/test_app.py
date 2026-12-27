"""Comprehensive functional, Light/Dark theme, and section-navigation tests."""
import time
from streamlit.testing.v1 import AppTest
from src.nl_sql_chat import build_analytics_sqlite_conn, generate_sql_and_answer, STARTER_QUESTIONS


def test_chat():
    t0 = time.time()
    conn = build_analytics_sqlite_conn()
    print(f"SQLite built in {time.time() - t0:.2f}s")
    queries = STARTER_QUESTIONS + [
        "Why are night orders losing money?",
        "Which city lost the most money at night?",
        "Show Week 9 night orders and margin by city",
        "SELECT city, COUNT(*) AS n FROM orders_delivered WHERE since_launch = 1 GROUP BY city",
        "DELETE FROM orders_delivered",
    ]
    for i, q in enumerate(queries[:-1]):
        t1 = time.time()
        r = generate_sql_and_answer(q, conn)
        assert "error" not in r, f"Query failed: {q} -> {r}"
        assert len(r["df"]) > 0, f"Empty result for: {q}"
        print(f"  Q{i} ({q[:38]}): {len(r['df'])} rows in {time.time() - t1:.3f}s")
    worst_city = generate_sql_and_answer("Which city lost the most money at night?", conn)
    assert worst_city["chart_sort"] == "asc", f"Expected asc chart_sort, got {worst_city.get('chart_sort')}"
    assert worst_city["df"].iloc[0]["city"] == "Gurugram", f"Expected Gurugram (largest total loss) first, got {worst_city['df'].iloc[0]['city']}"
    assert worst_city["df"].sort_values("full_cm_per_order").iloc[0]["city"] == "Hyderabad"
    wk9_city = generate_sql_and_answer("Show Week 9 night orders and margin by city", conn)
    assert len(wk9_city["df"]) == 4, f"Expected 4 city rows for Week 9 night, got {len(wk9_city['df'])}"
    store_ext = generate_sql_and_answer("Which store has the highest and lowest night orders?", conn)
    assert int(store_ext["df"].iloc[0]["orders"]) >= int(store_ext["df"].iloc[-1]["orders"]), "Expected stores sorted by orders desc"
    ood = generate_sql_and_answer("What is the weather in Mumbai?", conn)
    assert "error" in ood, f"Expected OOD weather query to be rejected, got {ood}"
    blocked = generate_sql_and_answer(queries[-1], conn)
    assert "error" in blocked, "Expected non-SELECT query to be blocked"
    print(f"Chat tests passed ({len(queries) + 1} cases).")


def test_streamlit_app():
    t0 = time.time()
    at = AppTest.from_file("app.py", default_timeout=60)
    at.run()
    assert not at.exception, f"Default Light load raised exceptions: {at.exception}"

    # Default is now Dark Mode=True; toggle Light Mode ON, then back to Dark Mode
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

    # Click Ask-the-Data first starter button (button[4] after the 4 nav buttons) and assert it STAYS on Bonus & Ask Data!
    at.button[4].click().run()
    assert not at.exception, f"Ask-the-Data button click raised exceptions: {at.exception}"
    assert at.session_state["active_tab"] == "Bonus & Ask", "Tab reset after chat click!"

    # Back to Light Mode & Overview filters
    at.toggle[0].set_value(False).run()
    at.button[0].click().run()
    at.selectbox[0].set_value("All 16 Weeks").run()
    at.selectbox[1].set_value("Night (00:00\u201304:00 IST)").run()
    at.selectbox[2].set_value("control").run()
    at.selectbox[1].set_value("04-06 Early AM (\u20b942 rider)").run()
    assert not at.exception, f"Filter sequence raised exceptions: {at.exception}"

    print(f"Streamlit AppTest (Light/Dark + all 4 sections + Ask-the-Data persistence) passed in {time.time() - t0:.2f}s with 0 exceptions!")


if __name__ == "__main__":
    test_chat()
    test_streamlit_app()
