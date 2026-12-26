# Zippto Night Owl: are late-night orders making or losing money?

**Answer:** losing. Night orders make -Rs 21.52 each after all costs; day orders make Rs 97.17.

- Report and CFO memo: [report/Zippto_Night_Owl_Report.pdf](report/Zippto_Night_Owl_Report.pdf)
- The 12 answers with queries: [results/answers.md](results/answers.md)
- Dashboard: `app.py` (Streamlit)

## Reproduce
Download the dataset from the challenge page and unzip it, then:

    pip install -r requirements.txt -r requirements-analysis.txt
    python build.py path/to/zippto_night_owl_v1.1     # SQL in sql/, run on SQLite
    python analysis/experiment.py
    python analysis/scenarios_forecast.py
    python analysis/verify.py path/to/zippto_night_owl_v1.1   # independent pandas check
    python report/make_report.py
    streamlit run app.py

## Layout
| Path | Contents |
|---|---|
| sql/01_clean.sql | Cleaning, refunds, margin components, store-nights |
| sql/02_questions.sql | The 12 questions |
| sql/03_unit_economics.sql | Margin by hour band and city |
| analysis/ | Experiment, scenarios, forecast, verification |
| data/ | Cleaned extracts the dashboard reads |
| results/ | Output tables |

Built with AI assistance (Claude); see the AI judgment section of the report.
