# Project Status

**Last updated:** 9 December 2026, Asia/Kolkata

## Completion snapshot

| Workstream | Status | Verified evidence |
|---|---|---|
| Source dataset and cleaning | Complete | IBM HR source: 1,470 records and 35 original columns; cleaned analysis dataset: 1,470 records and 42 columns. |
| Python analytics and notebook | Complete | Executed notebook is saved; KPIs reconcile to 237 attrited employees and a 16.122449% attrition rate. |
| Automated tests | Complete | `scripts/run_tests.py` recorded **16 passed**. |
| Oracle assets | Partial | Oracle-compatible DDL, load, validation, analytical-query, view, and acceptance-test scripts pass static validation; no native Oracle execution environment is available. |
| Power BI assets | Partial | DAX, Power Query, theme, dashboard specification, preview, and source CSVs are supplied; Power BI Desktop is unavailable, so no genuine `.pbix` is claimed. |
| SRS and supporting documents | Complete | SRS DOCX/PDF, data-quality report, insights summary, acceptance report, traceability matrix, diagrams, and viva preparation are present and checked. |
| Presentation | Complete | Editable PPTX and an 18-slide PDF are present; the final layout correction and post-conversion visual checks passed. |
| Final portal package | Complete | `FINAL_SUBMISSION/` contains exactly four validated files; `scripts/verify_submission.py` returned `PASS`. |
| GitHub repository | Complete | Private repository published and `main` branch verified: https://github.com/Neil-166/hcltech-employee-attrition-analysis |
| Demo video | Partial | A recording guide and script are included; no genuine recording is claimed. |

## Verified analytical snapshot

| Metric | Value |
|---|---:|
| Total employees | 1,470 |
| Attrited employees | 237 |
| Retained employees | 1,233 |
| Attrition rate | 16.122449% |
| Retention rate | 83.877551% |

The same values are cross-checked in the executed notebook, generated CSV outputs, SRS, presentation, and final dataset.

## Required portal package

`FINAL_SUBMISSION/` contains exactly the following files, each below the 100 MB portal limit:

1. `01_SRS_Employee_Attrition.docx` — 1,009,651 bytes
2. `02_Project_Presentation.pdf` — 653,150 bytes, 18 pages
3. `03_Python_Code_With_Output.pdf` — 2,279,901 bytes, 40 pages
4. `04_Employee_Attrition_Dataset.csv` — 315,807 bytes, 1,470 × 42

## Requirement status

The refreshed traceability matrix records **10 PASS, 3 PARTIAL, 0 PENDING** items. The remaining partial items are native Oracle execution, native Power BI `.pbix` authoring/validation, and recording a genuine demo video. These are explicitly documented rather than represented as complete.

## External follow-up

1. Grant the instructor/reviewer access to the private GitHub repository if they need to open the link.
2. Run the SQL scripts in an Oracle environment and retain real execution evidence.
3. Use Power BI Desktop on Windows to author and visually validate the supplied dashboard as a genuine `.pbix` file.
4. Record and review a genuine 4–6 minute demo video using `demo/Demo_Recording_Guide.md`.
5. Upload the four validated files through the HCLTech portal manually; portal submission itself was not automated.
