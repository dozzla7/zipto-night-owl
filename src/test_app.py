"""Comprehensive functional & filter-interaction tests for SQLite chat and Streamlit app.py."""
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
    assert not at.exception, f"Default load raised exceptions: {at.exception}"

    # Test switching timeframe to All 16 Weeks
    at.radio[0].set_value("All 16 Weeks").run()
    assert not at.exception, f"All 16 Weeks filter raised exceptions: {at.exception}"

    # Test switching Hour Band to Night (00:00-04:00 IST)
    at.selectbox[0].set_value("Night (00:00\u201304:00 IST)").run()
    assert not at.exception, f"Night filter raised exceptions: {at.exception}"

    # Test switching Experiment Group to control
    at.selectbox[1].set_value("control").run()
    assert not at.exception, f"Control filter raised exceptions: {at.exception}"

    # Test 04-06 Early AM empty slice (should warn cleanly, not crash)
    at.selectbox[0].set_value("04-06 Early AM (\u20b942 rider)").run()
    assert not at.exception, f"Empty hour slice raised exceptions: {at.exception}"

    # Reset and click first Ask-the-Data starter button
    at.selectbox[0].set_value("All Hours").run()
    at.selectbox[1].set_value("All").run()
    at.button[0].click().run()
    assert not at.exception, f"Ask-the-Data button click raised exceptions: {at.exception}"

    print(f"Streamlit AppTest (6 interactive filter & chat states) passed in {time.time() - t0:.2f}s with 0 exceptions!")


if __name__ == "__main__":
    test_chat()
    test_streamlit_app()
