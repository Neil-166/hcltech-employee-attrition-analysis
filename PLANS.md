# Implementation Roadmap and Acceptance Criteria

## Delivery roadmap

| Phase | Work | Completion evidence |
|---|---|---|
| 1 | Inspect workspace, tools, source workbook, and dataset | Environment record in `PROJECT_STATUS.md` |
| 2 | Establish project controls | This file, `AGENTS.md`, status log, traceability matrix |
| 3–7 | Validate dataset, clean data, engineer features, calculate KPIs, and run EDA | Executed pipeline, cleaned CSV, outputs, 12 charts |
| 8 | Produce Oracle-compatible schema, load guide, queries, views, and static checks | `sql/` scripts and execution-status statement |
| 9–10 | Produce diagrams and Power BI-ready assets | Diagram sources/renders, DAX, M query, theme, setup guide, preview |
| 11–12 | Execute tests and manual KPI reconciliation | Pytest output, `test_results.csv`, arithmetic evidence |
| 13–16 | Generate QA report, SRS, notebook PDF, presentation and PDFs | Rendered/inspected artifacts |
| 17–21 | Assemble submission package and final QA | Four validated files, checklist, acceptance report |

## Acceptance criteria

| ID | Criterion | Evidence target |
|---|---|---|
| AC-01 | Verified IBM HR dataset source, schema, and original/cleaned dimensions | `data/DATA_SOURCE.md`, data-quality output |
| AC-02 | Correct overall, department, tenure, and salary-band attrition rates | KPI and analysis CSVs; manual reconciliation |
| AC-03 | At least 12 readable, chart-supported visualizations | `outputs/charts/` |
| AC-04 | Python pipeline and executed notebook complete without unhandled errors | Build and notebook status |
| AC-05 | Oracle SQL DDL, load, validation, analytical queries, and views are supplied | `sql/` |
| AC-06 | Power BI-ready assets include Department and Gender slicer design | `powerbi/` setup materials |
| AC-07 | Mandatory missing-tenure, outlier, and single-employee tests execute | pytest/test report |
| AC-08 | Data-quality report, SRS, presentation, viva material, and demo guidance are produced | `docs/`, `presentation/`, `demo/` |
| AC-09 | Final submission has exactly four meaningful files below 100 MB | `FINAL_SUBMISSION/` validation |
| AC-10 | External/unavailable work is honestly documented | status and acceptance reports |
