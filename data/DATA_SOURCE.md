# Dataset provenance and use notes

## Source verified on 8 December 2026

The analysis uses the standard **IBM HR Employee Attrition** sample file published in IBM's archived repository:

- Repository: https://github.com/IBM/employee-attrition-aif360
- Reference data file: https://github.com/IBM/employee-attrition-aif360/blob/master/data/emp_attrition.csv
- Local preserved raw file: `data/raw/IBM_HR_Employee_Attrition.csv`
- SHA-256: `a5c31e38bd7fafc9bc333884eb181b06b41b8e5e488e8f7ccb27199fb3be7659`
- Verified dimensions: 1,470 rows and 35 source columns
- Verified class counts: 237 `Yes` and 1,233 `No` values in `Attrition`

The local input was compared byte-for-byte with IBM's archived `data/emp_attrition.csv` on the verification date. The matching SHA-256 hash confirms that the file used by this project is the same reference file.

## Licence and redistribution position

IBM's repository README identifies the employee-attrition data as supplied by Kaggle and lists two data licences:

- **Database:** Open Database License (ODbL) 1.0
- **Contents:** Database Contents License (DbCL) 1.0

The repository's Apache-2.0 licence applies to its code pattern, not automatically to the dataset. Any sharing of the raw or derived database should retain attribution and follow the applicable ODbL/DbCL terms, including any share-alike obligations. This project retains the raw dataset only for coursework analysis and cites the IBM repository above.

## Interpretation limits

The dataset is a fictional/synthetic IBM Watson Analytics learning sample, not IBM's real workforce records. It is an undated snapshot. Therefore:

- The analysis reports the share of records marked `Attrition = Yes`; it is not an annual attrition rate.
- It does not identify when an employee left, whether attrition was voluntary, or causal reasons for leaving.
- `MonthlyIncome`, `DailyRate`, `HourlyRate`, and `MonthlyRate` are presented as source units because the dataset documentation does not specify a currency.
- Results support aggregate learning and discussion only. They must not be used to make automated decisions about an individual employee.

## Processing lineage

1. Preserve the verified source CSV unchanged in `data/raw/`.
2. Run `python -m src.main` from the project virtual environment.
3. Create the analysis-ready `data/processed/Employee_Attrition_Cleaned.csv` and all aggregate outputs from that file.

The data dictionary records the source fields and engineered fields used by the pipeline.
