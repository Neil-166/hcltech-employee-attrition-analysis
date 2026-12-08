# Employee Attrition Analysis Demo Video Script

Target duration: 4–6 minutes  
Status: recording script only. Do not claim that an MP4 exists unless a genuine screen recording has been made.

## 0:00–0:25 — Introduction

Say: “Hello, I am Neil Dua. This is my HCLTech Employee Attrition Analysis project for Project No. 10. I built a reproducible workflow to validate IBM HR data and study employee attrition patterns.”

Show: the project root and the README or project overview.

## 0:25–0:50 — Problem and objective

Say: “The objective is to calculate attrition accurately and compare it across departments, tenure groups, salary bands, job roles, overtime status, and other available HR fields. The results describe associations, not causes.”

Show: `docs/SRS_Employee_Attrition_Analysis.pdf` or the notebook introduction.

## 0:50–1:20 — Dataset and data quality

Say: “The original IBM HR dataset is kept separately from the cleaned dataset. The workflow checks missing values, duplicate employee IDs, duplicate rows, invalid attrition values, salary values, missing tenure, and salary outliers.”

Show: `data/DATA_SOURCE.md`, the raw/processed folders, then `docs/Data_Quality_Report.pdf`.

## 1:20–1:55 — Python workflow and KPIs

Say: “Python loads the data, validates it, creates analytical groups, and calculates KPIs dynamically. The overall output contains 1,470 employees and an attrition rate of 16.12%.”

Show: `notebooks/Employee_Attrition_Analysis.ipynb`, then `outputs/KPI_Summary.csv` and `outputs/Manual_KPI_Verification.csv`.

## 1:55–2:35 — Charts and insights

Say: “The charts use the same grouped CSVs that power the KPI summaries. I interpret a higher observed rate as a pattern to investigate, not proof that the category caused attrition.”

Show: 02_department_attrition.png, 03_tenure_attrition.png, 04_salary_band_attrition.png, 07_overtime_attrition.png.

Say these evidence-backed insights:
- Overall attrition is a minority outcome in the analysed sample. Evidence: 237 of 1470 employees are marked as attrited (16.12%).
- Employees marked as working overtime have a different attrition rate from those not marked for overtime. Evidence: Yes: 127 attrited out of 416 employees (30.53%). No: 110 attrited out of 1054 employees (10.44%).
- One department has the highest observed attrition rate among non-tiny department groups. Evidence: Sales: 92 attrited out of 446 employees (20.63%).
- A tenure group has the highest observed attrition rate among interpretable tenure groups. Evidence: 0–2 years: 102 attrited out of 342 employees (29.82%).
- A job role has the highest observed attrition rate among roles with at least five employees. Evidence: Sales Representative: 33 attrited out of 83 employees (39.76%).

## 2:35–3:10 — Oracle SQL implementation

Say: “The SQL package includes DDL, loading guidance, validation, analytical queries, and views. It uses Oracle syntax, CASE WHEN, GROUP BY, CTEs, joins, and zero-denominator protection.”

Show: `sql/` and the view definitions.

Status statement: Show the prepared SQL files and state that native Oracle execution is pending unless an Oracle run log is available.

## 3:10–3:40 — Power BI dashboard design

Say: “The dashboard design includes KPI cards, attrition charts, Department and Gender slicers, and drill-down paths. The DAX measures follow the same KPI definitions as Python and SQL.”

Show: `powerbi/` setup assets.

Status statement: Show the Power BI setup assets and state that a native PBIX file is pending unless Power BI Desktop has created and validated one.

## 3:40–4:15 — Testing and acceptance checks

Say: “The project tests missing tenure, salary outliers, single-employee departments, duplicate data, invalid values, band boundaries, KPI accuracy, and zero denominators. Test evidence is stored separately from the narrative reports.”

Show: `outputs/test_results.csv`, `outputs/Test_Report.pdf`, and the requirement traceability matrix.

## 4:15–4:40 — Conclusion

Say: “The project delivers a repeatable employee-attrition analysis workflow with traceable data-quality checks, consistent calculations, visual evidence, and documented external limitations. Thank you.”

Show: the presentation closing slide and project folder structure.
