# Zippto Night Owl: Profitability & Experiment Readout

> **Executive Verdict:** Late-night delivery (`00:00–04:00 IST`) currently loses **-₹21.52/order (-₹6,31,513 over 8 weeks)**, yet variable unit economics are **margin-positive (+₹48.71/order)**. Ending the ₹0 night free-delivery waiver (whose +14.85% lift decayed to -0.03% by Week 8 with zero daytime halo) and keeping Bengaluru & Mumbai open at the standard ₹25 fee while pausing/hubbing Gurugram & Hyderabad turns Night Owl profitable (**+₹71,060 / 8w**, a **+₹7.03L swing**).

---

## Live Deliverables
* **Interactive Dashboard:** [https://zipto-night-owl.streamlit.app/](https://zipto-night-owl.streamlit.app/)
* **Full Analytical Report (PDF, includes 1-page CFO Memo on Page 1):** [`reports/Zippto_Night_Owl_Report.pdf`](reports/Zippto_Night_Owl_Report.pdf)
* **Standalone 1-Page CFO Memo (PDF):** [`reports/Zippto_CFO_Memo_1Page.pdf`](reports/Zippto_CFO_Memo_1Page.pdf)
* **SQL Queries (Q1–Q12):** [`sql/12_questions.sql`](sql/12_questions.sql)

---

## Key Results Summary (The 12 Business Questions)
| # | Question | Verified Answer |
|---|---|---|
| Q1 | Delivered orders after cleaning (16 weeks) | **316,981** |
| Q2 | Net GMV by city since launch (ranked) | **1. Bengaluru** ₹3,21,23,771.74 · **2. Mumbai** ₹2,91,64,027.49 · **3. Gurugram** ₹1,70,17,372.66 · **4. Hyderabad** ₹1,68,15,852.52 |
| Q3 | Share of post-launch orders at night (00:00–04:00 IST) | **16.89%** (`29,343 / 173,726`) |
| Q4 | Average Order Value (GMV) since launch | **Night:** ₹475.08 · **Day:** ₹575.30 |
| Q5 | On-time % (delivered ≤ promised minutes) since launch | **Night:** 80.31% · **Day:** 66.58% |
| Q6 | Contribution margin per order since launch | **Night:** -₹21.52 · **Day:** +₹97.17 |
| Q7 | City with most negative CM per night order | **Hyderabad** (-₹52.14), followed by Gurugram (-₹50.65), Mumbai (-₹9.41), Bengaluru (-₹1.77) |
| Q8 | Night repeat rate (2+ night orders since launch) | **85.72%** (`7,687 / 8,968` night customers) |
| Q9 | Refund rate (refunded GMV as % of GMV) since launch | **Night:** 2.72% · **Day:** 1.81% |
| Q10 | Duplicate order rows removed | **3,702** total raw `order_id` duplicates (`3,685` non-test + `17` in test orders; `1,133` exact + `2,569` differing raw cols) |
| Q11 | Raw rows stamped in UTC | **102,224** (`source_system = 'legacy_pos'`, ending in `'Z'`) |
| Q12 | Experiment: night orders / assigned user & % lift | **Free Delivery:** `0.7467` vs **Control:** `0.6501` (**+14.85% lift**, `p = 1.66e-10`) |

---

## Repository Structure
```text
├── app.py                              # Multi-tab Streamlit dashboard + Ask-the-Data SQL chat
├── requirements.txt
├── sql/
│   └── 12_questions.sql                # Reproducible SQL queries for Q1–Q12
├── src/
│   ├── clean_data.py                   # M1 cleaning & reconciliation pipeline -> data/processed/
│   ├── verify_12_questions.py          # M2 unit economics & SQLite verification of Q1–Q12
│   ├── experiment_analysis.py          # M4 randomization/SRM, ITT effects, novelty & city subgroups
│   ├── bonus_analyses.py               # CUPED check, daytime halo DiD, 4-week demand forecast
│   ├── nl_sql_chat.py                  # Safe read-only NL-to-SQL engine for Bonus Chat
│   ├── generate_charts_and_report.py   # Generates report figures & HTML for PDF export
│   └── test_app.py                     # Automated SQL chat & Streamlit AppTest verification
├── data/processed/                     # Clean Parquet artifacts & JSON summaries
└── reports/
    ├── Zippto_Night_Owl_Report.pdf     # Complete report (CFO Memo + M1–M4 + M7 + Bonus)
    └── Zippto_CFO_Memo_1Page.pdf       # Standalone 1-page CFO Memo
```

---

## Reproduce Locally
```bash
pip install -r requirements.txt
python src/clean_data.py
python src/verify_12_questions.py
python src/experiment_analysis.py
python src/bonus_analyses.py
python -m src.test_app
streamlit run app.py
```
