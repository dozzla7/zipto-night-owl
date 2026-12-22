"""Smoke & functional test for Ask-the-Data SQL engine and Streamlit app.py."""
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
        print(f"  Q{i}: {len(r['df'])} rows in {time.time() - t1:.3f}s")
    blocked = generate_sql_and_answer(queries[-1], conn)
    assert "error" in blocked, "Expected non-SELECT query to be blocked"
    print(f"Chat tests passed ({len(queries)} cases).")


def test_streamlit_app():
    t0 = time.time()
    at = AppTest.from_file("app.py", default_timeout=60)
    at.run()
    assert not at.exception, f"Streamlit AppTest raised exceptions: {at.exception}"
    print(f"Streamlit AppTest passed in {time.time() - t0:.2f}s with 0 exceptions!")
    print("Metrics rendered:", [m.label + "=" + str(m.value) for m in at.metric])


if __name__ == "__main__":
    test_chat()
    test_streamlit_app()
