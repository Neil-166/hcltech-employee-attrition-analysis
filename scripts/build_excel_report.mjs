/**
 * Build the requested Excel analytical workbook from CSV outputs.
 *
 * This script intentionally uses @oai/artifact-tool for XLSX authoring rather
 * than a Python workbook writer. The CSV files remain the reproducible source
 * of each reported table.
 */

import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const root = process.cwd();
const outputs = path.join(root, "outputs");
const previewDir = path.join(root, ".tmp", "excel_previews");
const reportPath = path.join(outputs, "Employee_Attrition_Analysis.xlsx");
const fontFamily = "Helvetica Neue";
const navy = "#0F172A";
const blue = "#2563EB";
const teal = "#0D9488";
const orange = "#EA580C";
const slate = "#1E293B";
const light = "#F8FAFC";
const border = "#CBD5E1";

function columnName(index) {
  let output = "";
  let value = index + 1;
  while (value > 0) {
    const remainder = (value - 1) % 26;
    output = String.fromCharCode(65 + remainder) + output;
    value = Math.floor((value - 1) / 26);
  }
  return output;
}

function parseCsv(text) {
  const rows = [];
  let row = [];
  let field = "";
  let quoted = false;
  for (let index = 0; index < text.length; index += 1) {
    const char = text[index];
    if (quoted) {
      if (char === '"' && text[index + 1] === '"') {
        field += '"';
        index += 1;
      } else if (char === '"') {
        quoted = false;
      } else {
        field += char;
      }
    } else if (char === '"') {
      quoted = true;
    } else if (char === ",") {
      row.push(field);
      field = "";
    } else if (char === "\n") {
      row.push(field.replace(/\r$/, ""));
      rows.push(row);
      row = [];
      field = "";
    } else {
      field += char;
    }
  }
  if (field.length > 0 || row.length > 0) {
    row.push(field.replace(/\r$/, ""));
    rows.push(row);
  }
  if (rows.length === 0) return { headers: [], rows: [] };
  const headers = rows[0].map((value, index) => (index === 0 ? value.replace(/^\uFEFF/, "") : value));
  return { headers, rows: rows.slice(1).filter((values) => values.some((value) => value !== "")) };
}

function typedValue(value) {
  if (value === "") return null;
  if (value === "True") return true;
  if (value === "False") return false;
  if (/^-?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/.test(value)) return Number(value);
  return value;
}

async function readCsv(filename) {
  const contents = await fs.readFile(path.join(outputs, filename), "utf8");
  const parsed = parseCsv(contents);
  return { headers: parsed.headers, rows: parsed.rows.map((row) => row.map(typedValue)) };
}

function setColumnWidth(sheet, columnIndex, width) {
  sheet.getCell(0, columnIndex).format.columnWidth = width;
}

function applyTitle(sheet, title, tabName, endColumn) {
  sheet.showGridLines = false;
  setColumnWidth(sheet, 0, 2.83203125);
  sheet.getRange(`B2:${endColumn}2`).format.borders = { bottom: { style: "thin", color: border } };
  sheet.getRange("B2").values = [[title]];
  sheet.getRange("B2").format.font = { name: fontFamily, size: 14, bold: true, color: navy };
  sheet.getRange("B3").values = [[tabName]];
  sheet.getRange("B3").format.font = { name: fontFamily, size: 10, color: slate, italic: true };
  sheet.getRange("A2").values = [["x"]];
  sheet.getRange("A2").format.font = { name: fontFamily, size: 8, color: "#94A3B8" };
  sheet.getRange(`B2:${endColumn}2000`).format.verticalAlignment = "center";
}

function writeNote(sheet, text, endColumn) {
  sheet.getRange("B5").values = [[text]];
  sheet.getRange(`B5:${endColumn}5`).format.font = { name: fontFamily, size: 9, color: slate, italic: true };
}

function writeTable(sheet, source, startCell, tableName, columnWidths = {}) {
  const match = /^([A-Z]+)(\d+)$/.exec(startCell);
  const startColumnLetters = match[1];
  const startRow = Number(match[2]);
  const startColumn = startColumnLetters.split("").reduce((accumulator, character) => accumulator * 26 + character.charCodeAt(0) - 64, 0) - 1;
  const values = [source.headers, ...source.rows];
  const endColumnIndex = startColumn + source.headers.length - 1;
  const endColumn = columnName(endColumnIndex);
  const endRow = startRow + source.rows.length;
  sheet.getRange(startCell).write(values);
  const totalRange = sheet.getRange(`${startColumnLetters}${startRow}:${endColumn}${endRow}`);
  const headerRange = sheet.getRange(`${startColumnLetters}${startRow}:${endColumn}${startRow}`);
  totalRange.format.font = { name: fontFamily, size: 10, color: slate };
  headerRange.format = {
    fill: navy,
    font: { name: fontFamily, size: 10, bold: true, color: "#FFFFFF" },
    horizontalAlignment: "center",
    verticalAlignment: "center",
    wrapText: true,
  };
  headerRange.format.rowHeight = 26;
  if (source.rows.length > 0) {
    const bodyRange = sheet.getRange(`${startColumnLetters}${startRow + 1}:${endColumn}${endRow}`);
    bodyRange.format.rowHeight = 14;
    bodyRange.format.borders = { insideHorizontal: { style: "thin", color: border } };
    bodyRange.format.verticalAlignment = "center";
  }
  for (let index = 0; index < source.headers.length; index += 1) {
    const header = source.headers[index];
    const width = columnWidths[header] ?? 14;
    setColumnWidth(sheet, startColumn + index, width);
  }
  const table = sheet.tables.add(`${startColumnLetters}${startRow}:${endColumn}${endRow}`, true, tableName);
  table.showFilterButton = true;
  return { startRow, endRow, startColumn, endColumnIndex, startColumnLetters, endColumn };
}

function formatKpiValues(sheet, tableInfo, source) {
  const valueIndex = source.headers.indexOf("Value");
  const unitIndex = source.headers.indexOf("Unit");
  if (valueIndex < 0 || unitIndex < 0) return;
  const valueColumn = columnName(tableInfo.startColumn + valueIndex);
  source.rows.forEach((row, rowIndex) => {
    const cell = sheet.getRange(`${valueColumn}${tableInfo.startRow + 1 + rowIndex}`);
    if (row[unitIndex] === "%") cell.format.numberFormat = '0.0"%"';
    else if (row[unitIndex] === "employees") cell.format.numberFormat = "#,##0";
    else cell.format.numberFormat = "#,##0.00";
  });
}

function formatAnalysisTable(sheet, tableInfo, source) {
  const rateIndex = source.headers.indexOf("AttritionRate");
  const numericColumns = ["TotalEmployees", "AttritedEmployees", "RetainedEmployees"];
  if (rateIndex >= 0 && source.rows.length > 0) {
    sheet.getRange(`${columnName(tableInfo.startColumn + rateIndex)}${tableInfo.startRow + 1}:${columnName(tableInfo.startColumn + rateIndex)}${tableInfo.endRow}`).format.numberFormat = '0.0"%"';
  }
  numericColumns.forEach((header) => {
    const index = source.headers.indexOf(header);
    if (index >= 0 && source.rows.length > 0) {
      sheet.getRange(`${columnName(tableInfo.startColumn + index)}${tableInfo.startRow + 1}:${columnName(tableInfo.startColumn + index)}${tableInfo.endRow}`).format.numberFormat = "#,##0";
    }
  });
}

function addRateChart(sheet, tableInfo, source, title, positionStart, positionEnd) {
  const groupIndex = source.headers.indexOf("Group");
  const rateIndex = source.headers.indexOf("AttritionRate");
  if (groupIndex < 0 || rateIndex < 0 || source.rows.length === 0) return;
  const groupColumn = columnName(tableInfo.startColumn + groupIndex);
  const rateColumn = columnName(tableInfo.startColumn + rateIndex);
  const chart = sheet.charts.add("bar", [
    sheet.getRange(`${groupColumn}${tableInfo.startRow}:${groupColumn}${tableInfo.endRow}`),
    sheet.getRange(`${rateColumn}${tableInfo.startRow}:${rateColumn}${tableInfo.endRow}`),
  ]);
  chart.title = title;
  chart.titleTextStyle.typeface = fontFamily;
  chart.titleTextStyle.fontSize = 13;
  chart.legend = { position: "none" };
  chart.xAxis = { axisType: "textAxis", textStyle: { typeface: fontFamily, fontSize: 9 } };
  chart.yAxis = { numberFormatCode: '0.0"%"', numberFormatSourceLinked: false, textStyle: { typeface: fontFamily, fontSize: 9 } };
  chart.series.items[0].fill = blue;
  chart.setPosition(positionStart, positionEnd);
}

function addAttritionDonut(sheet, kpis, positionStart, positionEnd) {
  const rows = kpis.rows;
  const valueByMetric = Object.fromEntries(rows.map((row) => [row[0], row[1]]));
  const helper = {
    headers: ["Employee Status", "Employees"],
    rows: [["Retained", valueByMetric["Retained Employees"]], ["Attrited", valueByMetric["Attrited Employees"]]],
  };
  const helperInfo = writeTable(sheet, helper, "H7", "AttritionCompositionTable", { "Employee Status": 18, Employees: 13 });
  sheet.getRange(`I${helperInfo.startRow + 1}:I${helperInfo.endRow}`).format.numberFormat = "#,##0";
  const chart = sheet.charts.add("doughnut", sheet.getRange(`H${helperInfo.startRow}:I${helperInfo.endRow}`));
  chart.title = "Employee attrition composition";
  chart.titleTextStyle.typeface = fontFamily;
  chart.titleTextStyle.fontSize = 13;
  chart.legend = { position: "bottom", textStyle: { typeface: fontFamily, fontSize: 9 } };
  chart.setPosition(positionStart, positionEnd);
  return helperInfo;
}

async function main() {
  await fs.mkdir(previewDir, { recursive: true });
  const [kpis, cleanedData, department, tenure, salary, quality, tests] = await Promise.all([
    readCsv("KPI_Summary.csv"),
    readCsv(path.join("..", "data", "processed", "Employee_Attrition_Cleaned.csv")),
    readCsv("Department_Attrition.csv"),
    readCsv("Tenure_Attrition.csv"),
    readCsv("Salary_Band_Attrition.csv"),
    readCsv("Data_Quality_Summary.csv"),
    readCsv("test_results.csv"),
  ]);

  // The cleaned data lives outside outputs, so readCsv above needs an explicit path handler.
  // Re-read it here directly while preserving the same CSV parser and typed values.
  const processedContents = await fs.readFile(path.join(root, "data", "processed", "Employee_Attrition_Cleaned.csv"), "utf8");
  const processedParsed = parseCsv(processedContents);
  const processed = { headers: processedParsed.headers, rows: processedParsed.rows.map((row) => row.map(typedValue)) };

  const workbook = Workbook.create();
  const summarySheet = workbook.worksheets.add("KPI Summary");
  const cleanSheet = workbook.worksheets.add("Cleaned Data");
  const departmentSheet = workbook.worksheets.add("Department Analysis");
  const tenureSheet = workbook.worksheets.add("Tenure Analysis");
  const salarySheet = workbook.worksheets.add("Salary Analysis");
  const qualitySheet = workbook.worksheets.add("Data Quality");
  const testsSheet = workbook.worksheets.add("Test Results");

  applyTitle(summarySheet, "Employee Attrition KPI Summary", "KPI Summary", "R");
  writeNote(summarySheet, "Calculated from the verified IBM sample. Income uses source units because no currency is documented.", "R");
  const kpiInfo = writeTable(summarySheet, kpis, "B7", "KpiSummaryTable", { Metric: 31, Value: 17, Unit: 16, Definition: 60 });
  formatKpiValues(summarySheet, kpiInfo, kpis);
  addAttritionDonut(summarySheet, kpis, "K7", "R22");

  applyTitle(cleanSheet, "Analysis-ready employee records", "Cleaned Data", "AQ");
  writeNote(cleanSheet, "Processed copy of the raw IBM sample. Source fields are retained and seven documented derived fields are appended.", "AQ");
  const cleanInfo = writeTable(cleanSheet, processed, "B7", "CleanedDataTable", {
    Age: 8, Attrition: 10, BusinessTravel: 17, DailyRate: 11, Department: 24, DistanceFromHome: 18,
    Education: 10, EducationField: 21, EmployeeCount: 14, EmployeeNumber: 15, EnvironmentSatisfaction: 22,
    Gender: 10, HourlyRate: 12, JobInvolvement: 15, JobLevel: 10, JobRole: 24, JobSatisfaction: 16,
    MaritalStatus: 15, MonthlyIncome: 15, MonthlyRate: 13, NumCompaniesWorked: 20, Over18: 9,
    OverTime: 10, PercentSalaryHike: 18, PerformanceRating: 17, RelationshipSatisfaction: 22,
    StandardHours: 15, StockOptionLevel: 17, TotalWorkingYears: 18, TrainingTimesLastYear: 20,
    WorkLifeBalance: 16, YearsAtCompany: 16, YearsInCurrentRole: 18, YearsSinceLastPromotion: 24,
    YearsWithCurrManager: 23, AttritionFlag: 14, EmployeeStatus: 16, AgeGroup: 15, SalaryBand: 21,
    TenureGroup: 17, SatisfactionLevel: 20, MonthlyIncomeOutlier: 21,
  });
  // Keep identifier and headers available during review of the wide source table.
  cleanSheet.freezePanes.freezeRows(cleanInfo.startRow);
  cleanSheet.freezePanes.freezeColumns(2);
  ["Age", "DailyRate", "DistanceFromHome", "Education", "EmployeeCount", "EmployeeNumber", "EnvironmentSatisfaction", "HourlyRate", "JobInvolvement", "JobLevel", "JobSatisfaction", "MonthlyIncome", "MonthlyRate", "NumCompaniesWorked", "PercentSalaryHike", "PerformanceRating", "RelationshipSatisfaction", "StandardHours", "StockOptionLevel", "TotalWorkingYears", "TrainingTimesLastYear", "WorkLifeBalance", "YearsAtCompany", "YearsInCurrentRole", "YearsSinceLastPromotion", "YearsWithCurrManager", "AttritionFlag", "MonthlyIncomeOutlier"].forEach((header) => {
    const index = processed.headers.indexOf(header);
    if (index >= 0) cleanSheet.getRange(`${columnName(cleanInfo.startColumn + index)}${cleanInfo.startRow + 1}:${columnName(cleanInfo.startColumn + index)}${cleanInfo.endRow}`).format.numberFormat = "#,##0";
  });

  const analysisSheets = [
    { sheet: departmentSheet, source: department, tab: "Department Analysis", title: "Attrition analysis by department", note: "Rates use each department's own employee count as the denominator.", table: "DepartmentAnalysisTable", chart: "Department attrition rate" },
    { sheet: tenureSheet, source: tenure, tab: "Tenure Analysis", title: "Attrition analysis by tenure group", note: "Tenure group uses YearsAtCompany: 0–2, 3–5, 6–10, 11–20, Above 20, or Unknown.", table: "TenureAnalysisTable", chart: "Tenure-group attrition rate" },
    { sheet: salarySheet, source: salary, tab: "Salary Analysis", title: "Attrition analysis by monthly-income band", note: "Salary bands use source units; the underlying dataset does not document a currency.", table: "SalaryAnalysisTable", chart: "Salary-band attrition rate" },
  ];
  for (const item of analysisSheets) {
    applyTitle(item.sheet, item.title, item.tab, "P");
    writeNote(item.sheet, item.note, "P");
    const info = writeTable(item.sheet, item.source, "B7", item.table, { Group: 25, TotalEmployees: 17, AttritedEmployees: 20, RetainedEmployees: 20, AttritionRate: 16, SmallGroupFlag: 17 });
    formatAnalysisTable(item.sheet, info, item.source);
    addRateChart(item.sheet, info, item.source, item.chart, "J7", "P23");
  }

  applyTitle(qualitySheet, "Data-quality checks and cleaning evidence", "Data Quality", "L");
  writeNote(qualitySheet, "Pass means the verified source passed the stated check. Review identifies a condition requiring documented treatment.", "L");
  const qualityInfo = writeTable(qualitySheet, quality, "B7", "DataQualityTable", { Stage: 13, Check: 33, Count: 14, Status: 14, Notes: 62 });
  qualitySheet.freezePanes.freezeRows(qualityInfo.startRow);

  applyTitle(testsSheet, "Executed automated test evidence", "Test Results", "L");
  writeNote(testsSheet, "Results are parsed from pytest JUnit output. See outputs/pytest_results.xml and outputs/pytest_run.log for source evidence.", "L");
  const testInfo = writeTable(testsSheet, tests, "B7", "TestResultsTable", { TestName: 31, ExpectedResult: 64, ActualResult: 34, Status: 12, DurationSeconds: 16, Evidence: 29 });
  testsSheet.freezePanes.freezeRows(testInfo.startRow);
  const statusIndex = tests.headers.indexOf("Status");
  if (statusIndex >= 0 && tests.rows.length > 0) {
    const statusRange = testsSheet.getRange(`${columnName(testInfo.startColumn + statusIndex)}${testInfo.startRow + 1}:${columnName(testInfo.startColumn + statusIndex)}${testInfo.endRow}`);
    statusRange.conditionalFormats.add("containsText", { text: "Passed", format: { fill: "#DCFCE7", font: { color: "#166534", bold: true } } });
  }

  workbook.recalculate();
  await workbook.inspect({ kind: "workbook,sheet,table", maxChars: 5000, tableMaxRows: 3, tableMaxCols: 6 });
  for (const [sheetName, range, filename] of [
    ["KPI Summary", "A1:R23", "kpi_summary_preview.png"],
    ["Department Analysis", "A1:P24", "department_preview.png"],
    ["Tenure Analysis", "A1:P24", "tenure_preview.png"],
    ["Salary Analysis", "A1:P24", "salary_preview.png"],
    ["Data Quality", "A1:L28", "quality_preview.png"],
    ["Test Results", "A1:L26", "tests_preview.png"],
  ]) {
    const preview = await workbook.render({ sheetName, range, scale: 1, format: "png" });
    await fs.writeFile(path.join(previewDir, filename), new Uint8Array(await preview.arrayBuffer()));
  }
  const output = await SpreadsheetFile.exportXlsx(workbook);
  await output.save(reportPath);
  console.log(`Created ${reportPath}`);
  console.log(`Previews saved in ${previewDir}`);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
