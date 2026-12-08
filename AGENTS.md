# Employee Attrition Analysis — Project Instructions

## Project identity

- **Title:** Employee Attrition Analysis
- **Project number:** 10
- **Student:** Neil Dua, B.Tech Second Year, ABES Engineering College
- **Training partner:** HCLTech

## Working rules

1. Preserve the original IBM HR CSV in `data/raw/`; analysis uses the separately generated cleaned CSV.
2. Use calculated values from the checked dataset. Never hard-code result values or invent records, screenshots, executions, repository URLs, signatures, or approvals.
3. Keep the feature definitions identical across Python, Oracle SQL, Power BI, reports, and tests:
   - Attrition rate = attrited employees / total employees × 100.
   - Salary bands: Below 3,000; 3,000–5,999; 6,000–9,999; 10,000–14,999; 15,000 and above.
   - Tenure groups: 0–2 years; 3–5 years; 6–10 years; 11–20 years; Above 20 years; Unknown.
   - Age groups: Under 25; 25–34; 35–44; 45–54; 55 and above.
4. Use `pathlib` and repository-relative paths in Python. Reuse shared calculations rather than duplicating business logic.
5. Follow PEP 8, include docstrings for public functions, and write tests for normal and edge cases.
6. Use the visual palette consistently: navy `#0F172A`, blue `#2563EB`, teal `#0D9488`, slate background `#F8FAFC`, orange `#EA580C`, text `#1E293B`.
7. Native Oracle, Power BI Desktop/PBIX, GitHub publishing, and demo recording must be recorded as pending or blocked unless genuinely executed in an available environment.
8. Before claiming final artifacts are ready, run the available build/tests, validate file contents, and visually inspect generated PDFs, DOCX pages, and slides.

## Submission rules

- `FINAL_SUBMISSION/` contains only the four required files.
- Keep the source notebook, code, SQL, Power BI preparation assets, and supporting reports outside it.
- No sensitive values, credentials, virtual environments, or cache files are committed.
