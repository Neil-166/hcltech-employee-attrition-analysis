# Employee Attrition Analysis

Professional, reproducible employee attrition analysis for HCLTech Project No. 10, prepared by **Neil Dua** (B.Tech Second Year, ABES Engineering College).

## Project purpose

This project analyses the IBM HR Analytics Employee Attrition & Performance sample to describe workforce attrition patterns across departments, tenure, salary bands, job roles, overtime, satisfaction, and selected demographic groups. It is an analytical case study, not an individual employee decision tool. All findings are associations in a fictional, undated snapshot and must not be treated as causal conclusions.

## Official scope verified

Project No. 10 was verified in `ABES_2ndYearBTechDataAnalystProjectList 2.xlsx` (Sheet1, row 11). The required scope is Python EDA; Oracle SQL attrition analysis by department, tenure, and salary band; and a Power BI HR dashboard. Mandatory edge cases are missing tenure, salary outliers, and single-employee departments. Required dashboard slicers are Department and Gender.

## Dataset

- **Source:** IBM’s archived [employee-attrition-aif360 repository](https://github.com/IBM/employee-attrition-aif360), which points to the IBM HR sample supplied through Kaggle.
- **Data file:** `data/raw/IBM_HR_Employee_Attrition.csv`
- **Provenance:** the IBM repository identifies the database license as ODbL and data contents license as DbCL; code licensing does not automatically cover the data.
- **Important limitation:** this is fictional/synthetic practice data. It has no dates and documented income currency units are not assumed.

The exact source, validation checks, SHA-256 digest, and access date are recorded in `data/DATA_SOURCE.md` after the pipeline runs.

## Project structure

```text
data/           Raw, cleaned, and dictionary data
notebooks/      Executed EDA notebook
src/            Reusable analysis pipeline
sql/            Oracle-compatible DDL, loading, validation, queries, and views
powerbi/        DAX, Power Query, theme, mappings, and dashboard preview
outputs/        Charts, KPI/analysis tables, reports, and workbook
docs/           SRS, quality report, diagrams, viva notes
presentation/   Editable slide deck and exported PDF
demo/           Recording script and guide
tests/          Automated checks
scripts/        Reproducible build and submission utilities
FINAL_SUBMISSION/ Exactly four portal files
```

## Quick start

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m src.main
.venv/bin/python -m pytest -q
.venv/bin/python scripts/build_all.py
```

Run from the repository root. The build validates the raw data, generates the cleaned data and outputs, runs tests, executes the notebook, creates the reports, and assembles the portal package where supported by the local environment.

## KPI definitions

| KPI | Formula |
|---|---|
| Attrition rate | Attrited employees / total employees × 100 |
| Retention rate | Retained employees / total employees × 100 |
| Overtime attrition rate | Attrited overtime employees / total overtime employees × 100 |

Feature groups use consistent, documented boundaries:

- **Age:** Under 25, 25–34, 35–44, 45–54, 55 and above.
- **Monthly income:** Below 3,000; 3,000–5,999; 6,000–9,999; 10,000–14,999; 15,000 and above.
- **Tenure:** 0–2 years; 3–5 years; 6–10 years; 11–20 years; Above 20 years; Unknown.

## Oracle and Power BI

The Oracle scripts are designed for Oracle syntax and include DDL, loading instructions, validation queries, analysis views, and acceptance tests. Native Oracle execution requires an Oracle environment.

The Power BI folder contains dashboard-ready model assets, DAX, Power Query, a corporate theme, visual mappings, and an honest setup guide. Native `.pbix` authoring and validation require Power BI Desktop on Windows; this macOS build does not fabricate a PBIX file.

## Reproducibility and quality

The project uses the same analytical definitions in Python, Oracle, Power BI documentation, and test cases. The test suite includes required edge cases and validity checks. See `PROJECT_STATUS.md` for the current, evidence-based implementation state and `outputs/Requirement_Traceability_Matrix.csv` for requirement coverage.

## Publishing

The verified GitHub repository is [Neil-166/hcltech-employee-attrition-analysis](https://github.com/Neil-166/hcltech-employee-attrition-analysis). It is private by default; grant instructor or reviewer access before using the link for assessment. When changing visibility or redistributing data, review the ODbL/DbCL obligations and dataset redistribution terms first.
