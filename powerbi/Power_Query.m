// Employee Attrition Analysis — Power Query (M)
// Paste each query below into Power BI Desktop's Advanced Editor. The source CSV
// uses canonical IBM camel-case column names and is expected to be UTF-8/CSV.
// Change SourceCsvPath before first refresh. Do not use the preview as a PBIX.

// QUERY: Employee Analytics
let
    SourceCsvPath = "C:\\employee-attrition-analysis\\data\\processed\\Employee_Attrition_Cleaned.csv",
    Source = Csv.Document(
        File.Contents(SourceCsvPath),
        [Delimiter = ",", Columns = null, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    #"Trimmed Header Names" = Table.TransformColumnNames(#"Promoted Headers", each Text.Trim(_)),
    RemoveIfPresent = (inputTable as table, columnName as text) as table =>
        if Table.HasColumns(inputTable, columnName)
        then Table.RemoveColumns(inputTable, {columnName})
        else inputTable,
    ParseWholeNumber = (value as any) as nullable number =>
        try Int64.From(Number.FromText(Text.Trim(Text.From(value)), "en-US")) otherwise null,
    ParseDecimalNumber = (value as any) as nullable number =>
        try Number.FromText(Text.Trim(Text.From(value)), "en-US") otherwise null,
    // Recalculate all feature columns from source fields. MonthlyIncomeOutlier is
    // intentionally retained from the validated Python pipeline (it is an IQR flag).
    #"Removed Existing Derived Columns" = List.Accumulate(
        {"AttritionFlag", "EmployeeStatus", "AgeGroup", "SalaryBand", "TenureGroup", "SatisfactionLevel", "DepartmentKey", "JobRoleKey", "AgeGroupSort", "SalaryBandSort", "TenureGroupSort"},
        #"Trimmed Header Names",
        (state as table, current as text) => RemoveIfPresent(state, current)
    ),
    #"Trimmed Text Fields" = Table.TransformColumns(
        #"Removed Existing Derived Columns",
        {
            {"Attrition", each if _ = null then null else Text.Proper(Text.Trim(Text.From(_))), type text},
            {"Department", each if _ = null then "Unknown" else let v = Text.Trim(Text.From(_)) in if v = "" then "Unknown" else v, type text},
            {"JobRole", each if _ = null then "Unknown" else let v = Text.Trim(Text.From(_)) in if v = "" then "Unknown" else v, type text},
            {"Gender", each if _ = null then "Unknown" else let v = Text.Trim(Text.From(_)) in if v = "" then "Unknown" else v, type text},
            {"OverTime", each if _ = null then "Unknown" else Text.Proper(Text.Trim(Text.From(_))), type text}
        }
    ),
    #"Typed Columns" = Table.TransformColumns(
        #"Trimmed Text Fields",
        {
            {"Age", ParseWholeNumber, Int64.Type}, {"EmployeeNumber", ParseWholeNumber, Int64.Type}, {"MonthlyIncome", ParseDecimalNumber, type number},
            {"YearsAtCompany", ParseDecimalNumber, type number}, {"TotalWorkingYears", ParseDecimalNumber, type number},
            {"JobSatisfaction", ParseWholeNumber, Int64.Type}, {"EnvironmentSatisfaction", ParseWholeNumber, Int64.Type},
            {"WorkLifeBalance", ParseWholeNumber, Int64.Type}, {"DistanceFromHome", ParseDecimalNumber, type number},
            {"Education", ParseWholeNumber, Int64.Type}, {"PerformanceRating", ParseWholeNumber, Int64.Type},
            {"YearsSinceLastPromotion", ParseDecimalNumber, type number}, {"MonthlyIncomeOutlier", ParseWholeNumber, Int64.Type}
        }
    ),
    #"Added Attrition Flag" = Table.AddColumn(
        #"Typed Columns", "AttritionFlag",
        each if [Attrition] = "Yes" then 1 else if [Attrition] = "No" then 0 else null,
        Int64.Type
    ),
    #"Added Employee Status" = Table.AddColumn(
        #"Added Attrition Flag", "EmployeeStatus",
        each if [AttritionFlag] = 1 then "Attrited" else if [AttritionFlag] = 0 then "Retained" else "Unknown",
        type text
    ),
    #"Added Age Group" = Table.AddColumn(
        #"Added Employee Status", "AgeGroup",
        each if [Age] = null or [Age] < 0 then "Unknown"
        else if [Age] < 25 then "Under 25"
        else if [Age] <= 34 then "25–34"
        else if [Age] <= 44 then "35–44"
        else if [Age] <= 54 then "45–54"
        else "55 and above",
        type text
    ),
    #"Added Salary Band" = Table.AddColumn(
        #"Added Age Group", "SalaryBand",
        each if [MonthlyIncome] = null or [MonthlyIncome] <= 0 then "Unknown"
        else if [MonthlyIncome] < 3000 then "Below 3,000"
        else if [MonthlyIncome] < 6000 then "3,000–5,999"
        else if [MonthlyIncome] < 10000 then "6,000–9,999"
        else if [MonthlyIncome] < 15000 then "10,000–14,999"
        else "15,000 and above",
        type text
    ),
    #"Added Tenure Group" = Table.AddColumn(
        #"Added Salary Band", "TenureGroup",
        each if [YearsAtCompany] = null or [YearsAtCompany] < 0 then "Unknown"
        else if [YearsAtCompany] <= 2 then "0–2 years"
        else if [YearsAtCompany] <= 5 then "3–5 years"
        else if [YearsAtCompany] <= 10 then "6–10 years"
        else if [YearsAtCompany] <= 20 then "11–20 years"
        else "Above 20 years",
        type text
    ),
    #"Added Satisfaction Level" = Table.AddColumn(
        #"Added Tenure Group", "SatisfactionLevel",
        each if [JobSatisfaction] = null then "Unknown"
        else if [JobSatisfaction] <= 2 then "Low (1–2)"
        else if [JobSatisfaction] = 3 then "Medium (3)"
        else if [JobSatisfaction] = 4 then "High (4)"
        else "Unknown",
        type text
    ),
    #"Added Department Key" = Table.AddColumn(#"Added Satisfaction Level", "DepartmentKey", each [Department], type text),
    // Job roles are global descriptive values: Manager occurs in more than one
    // department in this dataset. Keeping this key independent of Department
    // matches the Oracle dim_job_role grain and avoids duplicate role members.
    #"Added Job Role Key" = Table.AddColumn(#"Added Department Key", "JobRoleKey", each [JobRole], type text),
    #"Added Age Group Sort" = Table.AddColumn(
        #"Added Job Role Key", "AgeGroupSort",
        each if [AgeGroup] = "Under 25" then 1 else if [AgeGroup] = "25–34" then 2
        else if [AgeGroup] = "35–44" then 3 else if [AgeGroup] = "45–54" then 4
        else if [AgeGroup] = "55 and above" then 5 else 6,
        Int64.Type
    ),
    #"Added Salary Band Sort" = Table.AddColumn(
        #"Added Age Group Sort", "SalaryBandSort",
        each if [SalaryBand] = "Below 3,000" then 1 else if [SalaryBand] = "3,000–5,999" then 2
        else if [SalaryBand] = "6,000–9,999" then 3 else if [SalaryBand] = "10,000–14,999" then 4
        else if [SalaryBand] = "15,000 and above" then 5 else 6,
        Int64.Type
    ),
    #"Added Tenure Group Sort" = Table.AddColumn(
        #"Added Salary Band Sort", "TenureGroupSort",
        each if [TenureGroup] = "0–2 years" then 1 else if [TenureGroup] = "3–5 years" then 2
        else if [TenureGroup] = "6–10 years" then 3 else if [TenureGroup] = "11–20 years" then 4
        else if [TenureGroup] = "Above 20 years" then 5 else 6,
        Int64.Type
    )
in
    #"Added Tenure Group Sort"

// QUERY: Dim Department
let
    Source = #"Employee Analytics",
    #"Selected Columns" = Table.SelectColumns(Source, {"DepartmentKey", "Department"}),
    #"Removed Duplicates" = Table.Distinct(#"Selected Columns"),
    #"Sorted Rows" = Table.Sort(#"Removed Duplicates", {{"Department", Order.Ascending}})
in
    #"Sorted Rows"

// QUERY: Dim Job Role
let
    Source = #"Employee Analytics",
    #"Selected Columns" = Table.SelectColumns(Source, {"JobRoleKey", "JobRole"}),
    #"Removed Duplicates" = Table.Distinct(#"Selected Columns"),
    #"Sorted Rows" = Table.Sort(#"Removed Duplicates", {{"JobRole", Order.Ascending}})
in
    #"Sorted Rows"
