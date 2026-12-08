# Power BI dashboard setup guide

## Delivery status

This repository contains the source assets needed to build the dashboard, but it does **not** include a `.pbix` file. Power BI Desktop and an Oracle client were not available in the development environment, so creating or claiming a native dashboard would be inaccurate. `Dashboard_Design_Preview.png` is a labelled design/data preview once generated; it is not a Power BI screenshot.

The dashboard should use the validated file at `data/processed/Employee_Attrition_Cleaned.csv`. Its expected encoding is UTF-8, delimiter is comma, and it retains the 35 standard IBM HR columns plus:

`AttritionFlag`, `EmployeeStatus`, `AgeGroup`, `SalaryBand`, `TenureGroup`, `SatisfactionLevel`, and `MonthlyIncomeOutlier`.

## Canonical feature definitions

Use the following rules in Python, Oracle, and Power BI. The Power Query script recomputes them instead of relying on the supplied labels.

| Feature | Definition |
|---|---|
| Attrition rate | Attrited employees ÷ total employees; format as a percentage |
| Employee status | `Attrited` when `AttritionFlag = 1`; `Retained` when `AttritionFlag = 0` |
| Age group | Under 25; 25–34; 35–44; 45–54; 55 and above; Unknown for missing/invalid age |
| Salary band | Below 3,000; 3,000–5,999; 6,000–9,999; 10,000–14,999; 15,000 and above; Unknown for missing/invalid salary |
| Tenure group | 0–2 years; 3–5 years; 6–10 years; 11–20 years; Above 20 years; Unknown for missing/invalid tenure |
| Satisfaction level | Low (1–2); Medium (3); High (4); Unknown when missing |

The monthly-income units are kept as supplied by the IBM dataset; the dashboard does not label them as a particular currency.

## Build steps in Power BI Desktop (Windows)

1. Open Power BI Desktop and choose **Get data → Blank query**.
2. In **Advanced Editor**, paste only the `Employee Analytics` section from [Power_Query.m](Power_Query.m). Change `SourceCsvPath` to the absolute path to the project's cleaned CSV, then name the query **Employee Analytics**.
3. Create two **Blank queries**. Paste the `Dim Department` and `Dim Job Role` sections from the same file and name them exactly **Dim Department** and **Dim Job Role**.
4. Check that numeric fields are numeric and that `EmployeeNumber` is a whole number. Enable load for all three queries, then choose **Close & Apply**.
5. In Model view, create two single-direction, one-to-many relationships:

   | From dimension | To fact table | Relationship |
   |---|---|---|
   | `Dim Department[DepartmentKey]` | `Employee Analytics[DepartmentKey]` | One to many, single direction |
   | `Dim Job Role[JobRoleKey]` | `Employee Analytics[JobRoleKey]` | One to many, single direction |

6. Select `AgeGroup`, `SalaryBand`, and `TenureGroup` in the fact table and use **Sort by column** with `AgeGroupSort`, `SalaryBandSort`, and `TenureGroupSort`, respectively.
7. Create a measure table (optional), paste each definition from [DAX_Measures.txt](DAX_Measures.txt), and format rate measures as **Percentage, two decimal places**. Format average income as a number with zero or two decimal places, without a currency symbol unless the source metadata establishes one.
8. Import [Dashboard_Theme.json](Dashboard_Theme.json) through **View → Themes → Browse for themes**.
9. Build the three pages below. For the Department and Gender slicers, use the specified fields and set the interactions to filter every page visual that represents employee scope.
10. Save as `powerbi/Employee_Attrition_Dashboard.pbix` on a Windows machine only after visually checking the data, filters, and visual interactions. Export screenshots/PDF only after native Power BI verification.

## Data-model design

`Employee Analytics` is a one-row-per-employee snapshot fact. `Dim Department` and `Dim Job Role` are descriptive dimensions. `JobRoleKey` is the normalized role name (rather than a Department–JobRole combination), because the source contains the **Manager** role in more than one department. The star-style model avoids bidirectional filters and keeps the Department slicer consistent across pages.

```text
Dim Department (1) ────────< Employee Analytics >──────── (1) Dim Job Role
                                    │
                           direct slicer fields:
                         Gender, AgeGroup, SalaryBand,
                         TenureGroup, OverTime
```

## Page 1 — Executive HR Overview

Use a 16:9 page with a navy header (`#0F172A`), light slate canvas (`#F8FAFC`), teal/blue accents, orange/red for attrition, and green/teal for retention.

| Visual | Required fields / measures | Notes |
|---|---|---|
| Card | `[Total Employees]` | Top KPI row |
| Card | `[Attrited Employees]` | Use muted orange/red accent |
| Card | `[Attrition Rate]` | Percentage, two decimals |
| Card | `[Retention Rate]` | Teal/green accent |
| Card | `[Average Monthly Income]` | Do not invent currency unit |
| Card | `[Average Tenure]` | Label in years |
| Donut chart | Legend: `EmployeeStatus`; Values: `[Total Employees]` | Attrited vs retained mix |
| Clustered bar | Axis: `Dim Department[Department]`; Values: `[Attrition Rate]` | Sort descending by rate |
| Clustered bar | Axis: `Dim Job Role[JobRole]`; Values: `[Attrition Rate]` | Show data labels and employee counts in tooltip |
| Column chart | Axis: `AgeGroup`; Values: `[Total Employees]`; Legend: `EmployeeStatus` | Sort by `AgeGroupSort` |
| Slicer | `Dim Department[Department]` | **Mandatory** |
| Slicer | `Employee Analytics[Gender]` | **Mandatory** |

## Page 2 — Attrition Drivers

| Visual | Required fields / measures | Notes |
|---|---|---|
| Column chart | Axis: `TenureGroup`; Values: `[Attrition Rate]` | Sort by `TenureGroupSort`; show `[Total Employees]` in tooltip |
| Column chart | Axis: `SalaryBand`; Values: `[Attrition Rate]` | Sort by `SalaryBandSort`; show counts in tooltip |
| Clustered column | Axis: `OverTime`; Values: `[Attrition Rate]` | Compare Yes vs No clearly |
| Clustered column | Axis: `JobSatisfaction`; Values: `[Attrition Rate]` | Include employee counts in tooltip |
| Clustered column | Axis: `WorkLifeBalance`; Values: `[Attrition Rate]` | Do not infer causation |
| Box-and-whisker visual* | Category: `EmployeeStatus`; Values: `MonthlyIncome` | *Optional custom visual; otherwise use a clustered column of average/median income |
| Slicers | Department, Gender, optional AgeGroup/SalaryBand/TenureGroup | Sync Department and Gender to all pages |

## Page 3 — Department Analysis

| Visual | Required fields / measures | Notes |
|---|---|---|
| Matrix | Rows: `Dim Department[Department]`, then `Dim Job Role[JobRole]`; Values: `[Total Employees]`, `[Attrited Employees]`, `[Attrition Rate]` | Turn on drill-down hierarchy |
| Clustered column | Axis: `Dim Department[Department]`; Values: `[Total Employees]`, `[Attrited Employees]` | Counts, not rates |
| Table | Department; `[Total Employees]`; `[Attrited Employees]`; `[Retained Employees]`; `[Attrition Rate]`; `[Department Attrition Rank]` | Conditional-format Attrition Rate |
| Drill-through page (optional) | Drill-through field: `Dim Department[Department]` | Add JobRole, TenureGroup, and OverTime details |

## Quality and reconciliation checklist

Before presenting or exporting the native dashboard, confirm all items below against the executed Python output and, when available, Oracle `VW_ATTRITION_KPI`.

- `Total Employees = Attrited Employees + Retained Employees`.
- `Attrition Rate = Attrited Employees ÷ Total Employees`, with no manually typed percentage.
- At least one department, one tenure group, and one salary band reconcile by both count and rate.
- Department and Gender slicers update all KPI cards and page visuals.
- The `Unknown` tenure/salary categories are retained, not silently dropped, if data quality issues exist.
- Salary outliers are flagged for review, not automatically removed.
- Use group counts in tooltips so small groups are interpreted responsibly.
- Clearly label dashboard conclusions as associations in a historical sample, not individual-level predictions or causal findings.

## Native completion record

| Item | Current status | Evidence needed before marking complete |
|---|---|---|
| Power BI project source assets | Complete | This folder's DAX, M, theme, setup guide, preview |
| `.pbix` build | Pending external Windows Power BI Desktop | Saved, opened `.pbix` with working filters |
| Dashboard screenshots / PDF export | Pending native build | Export generated from verified Power BI Desktop file |
| Oracle-source import alternative | Pending Oracle deployment | Refresh against `VW_EMPLOYEE_ANALYTICS` or documented Oracle table |
