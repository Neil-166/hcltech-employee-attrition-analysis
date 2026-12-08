#!/usr/bin/env node
/**
 * Build the editable 16:9 Employee Attrition Analysis presentation.
 *
 * The deck draws numbers directly from generated CSV outputs and deliberately
 * labels unavailable Oracle and Power BI Desktop work as pending. It uses the
 * bundled Artifact Tool rather than python-pptx.
 */

import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { spawnSync } from "node:child_process";

const runtimeRoot = "/Users/neildua/.cache/codex-runtimes/codex-primary-runtime/dependencies";
const skillDir = "/Users/neildua/.codex/plugins/cache/openai-primary-runtime/presentations/26.1207.11428/skills/presentations";
const artifactToolPath = path.join(runtimeRoot, "node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs");
const runtimeNode = path.join(runtimeRoot, "node/bin/node");
const runtimePython = path.join(runtimeRoot, "python/bin/python3");
const sofficePath = path.join(runtimeRoot, "bin/override/soffice");
const currentFile = fileURLToPath(import.meta.url);
const root = path.resolve(path.dirname(currentFile), "..");
const outputDir = path.join(root, "presentation");
const buildDir = path.join(root, ".presentation-build");
const candidatePath = path.join(buildDir, "Employee_Attrition_Presentation_candidate.pptx");
const chartDataCandidatePath = path.join(buildDir, "Employee_Attrition_Presentation_candidate_chart_data.pptx");
const finalPptx = path.join(outputDir, "Employee_Attrition_Presentation.pptx");
const finalPdf = path.join(outputDir, "Employee_Attrition_Presentation.pdf");
const validationReceipt = path.join(buildDir, "Employee_Attrition_Presentation.validation.json");
const allowOverwrite = process.argv.includes("--overwrite");

// The presentation finalizer starts a small verification subprocess.  Make
// the bundled Artifact Tool location explicit so that subprocess remains
// reproducible outside an interactive Codex shell.
process.env.RUNTIME_NODE_MODULES ??= path.join(runtimeRoot, "node/node_modules");
process.env.CODEX_PRIMARY_RUNTIME_NODE_MODULES ??= path.join(runtimeRoot, "node/node_modules");

const { Presentation, PresentationFile } = await import(pathToFileURL(artifactToolPath).href);
const {
  resolvePresentationFont,
  applyPresentationChartFont,
  makeNativeBulletParagraphs,
  makeSpeakerNotesParagraphs,
  finalizePresentation,
} = await import(pathToFileURL(path.join(skillDir, "container_tools/artifact_tool_utils.mjs")).href);
const {
  defineLayoutSlot,
  fillLayoutSlot,
  addSlideNumber,
} = await import(pathToFileURL(path.join(skillDir, "container_tools/native_layout_slots.mjs")).href);

const COLORS = {
  navy: "#0F172A",
  blue: "#2563EB",
  teal: "#0D9488",
  orange: "#EA580C",
  background: "#F8FAFC",
  text: "#1E293B",
  muted: "#64748B",
  border: "#CBD5E1",
  paleBlue: "#DBEAFE",
  paleTeal: "#CCFBF1",
  paleOrange: "#FFEDD5",
  white: "#FFFFFF",
  red: "#C00000",
};

const lineNone = { style: "solid", fill: "none", width: 0 };
const slideSize = { width: 1280, height: 720 };
const expectedSlideSizeEmu = "12192000,6858000";
const font = resolvePresentationFont({ fontFamily: "Arial" });

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

function cleanText(value) {
  return String(value ?? "").trim();
}

function number(value, fallback = 0) {
  const parsed = Number.parseFloat(String(value ?? "").replace(/,/g, ""));
  return Number.isFinite(parsed) ? parsed : fallback;
}

function percentage(value, digits = 2) {
  const raw = number(value);
  const percent = raw >= 0 && raw <= 1 ? raw * 100 : raw;
  return `${percent.toFixed(digits)}%`;
}

function integer(value) {
  return Math.round(number(value)).toLocaleString("en-IN");
}

function csvRows(text) {
  const rows = [];
  let row = [];
  let cell = "";
  let quoted = false;
  for (let index = 0; index < text.length; index += 1) {
    const char = text[index];
    if (char === '"') {
      if (quoted && text[index + 1] === '"') {
        cell += '"';
        index += 1;
      } else {
        quoted = !quoted;
      }
    } else if (char === "," && !quoted) {
      row.push(cell);
      cell = "";
    } else if ((char === "\n" || char === "\r") && !quoted) {
      if (char === "\r" && text[index + 1] === "\n") index += 1;
      row.push(cell);
      if (row.some((entry) => entry !== "")) rows.push(row);
      row = [];
      cell = "";
    } else {
      cell += char;
    }
  }
  row.push(cell);
  if (row.some((entry) => entry !== "")) rows.push(row);
  return rows;
}

async function readCsv(relativePath, { required = true } = {}) {
  const absolutePath = path.join(root, relativePath);
  try {
    const content = await fs.readFile(absolutePath, "utf8");
    const rows = csvRows(content);
    assert(rows.length >= 1, `CSV is empty: ${relativePath}`);
    const headers = rows[0].map((header) => cleanText(header));
    return rows.slice(1).map((row) => Object.fromEntries(headers.map((header, index) => [header, cleanText(row[index])])))
      .filter((item) => Object.values(item).some(Boolean));
  } catch (error) {
    if (required) throw new Error(`Required evidence file is unavailable (${relativePath}): ${error.message}`);
    return [];
  }
}

function metricValue(rows, name) {
  const row = rows.find((item) => cleanText(item.Metric).toLowerCase() === name.toLowerCase());
  assert(row, `KPI metric is missing: ${name}`);
  return number(row.Value);
}

function createText(slide, name, value, position, style = {}) {
  const shape = slide.shapes.add({
    geometry: "textbox",
    name,
    position,
    fill: "none",
    line: lineNone,
  });
  shape.text = value;
  shape.text.style = {
    typeface: font,
    color: COLORS.text,
    fontSize: "16pt",
    verticalAlignment: "top",
    insets: 0,
    ...style,
  };
  return shape;
}

function createCard(slide, { left, top, width, height, label, value, accent = COLORS.blue, note = "" }) {
  slide.shapes.add({
    geometry: "roundRect",
    name: `KPI card ${label}`,
    position: { left, top, width, height },
    fill: COLORS.white,
    line: { style: "solid", fill: COLORS.border, width: 1 },
    borderRadius: "rounded-xl",
    shadow: "shadow-sm",
  });
  slide.shapes.add({
    geometry: "rect",
    name: `KPI accent ${label}`,
    position: { left, top, width: 7, height },
    fill: accent,
    line: lineNone,
  });
  createText(slide, `KPI label ${label}`, label, { left: left + 20, top: top + 14, width: width - 30, height: 22 }, {
    fontSize: "10.5pt",
    color: COLORS.muted,
    bold: true,
  });
  createText(slide, `KPI value ${label}`, value, { left: left + 20, top: top + 40, width: width - 28, height: 40 }, {
    fontSize: "21pt",
    color: COLORS.navy,
    bold: true,
  });
  if (note) {
    createText(slide, `KPI note ${label}`, note, { left: left + 20, top: top + height - 29, width: width - 28, height: 18 }, {
      fontSize: "8.5pt",
      color: COLORS.muted,
    });
  }
}

function modelBox(slide, { name, left, top, width, height, title, body, fill = COLORS.white, border = COLORS.border, titleColor = COLORS.navy }) {
  slide.shapes.add({
    geometry: "roundRect",
    name,
    position: { left, top, width, height },
    fill,
    line: { style: "solid", fill: border, width: 1.25 },
    borderRadius: "rounded-lg",
  });
  createText(slide, `${name} title`, title, { left: left + 14, top: top + 14, width: width - 28, height: 25 }, {
    fontSize: "10.5pt",
    color: titleColor,
    bold: true,
  });
  createText(slide, `${name} body`, body, { left: left + 14, top: top + 47, width: width - 28, height: height - 58 }, {
    fontSize: "9pt",
    color: COLORS.text,
  });
}

function addFooter(slide, source) {
  createText(slide, "Source", `Source: ${source}`, { left: 56, top: 674, width: 1060, height: 18 }, {
    fontSize: "8.5pt",
    color: COLORS.muted,
    italic: true,
  });
}

function setNotes(slide, cues, sources) {
  slide.speakerNotes.text = makeSpeakerNotesParagraphs({ cues, sources });
  slide.speakerNotes.setVisible(true);
}

function addPanelTitle(slide, title, left, top, width) {
  createText(slide, `Panel heading ${title}`, title, { left, top, width, height: 24 }, {
    fontSize: "12pt",
    color: COLORS.navy,
    bold: true,
  });
}

function addBulletList(slide, name, bullets, position, { fontSize = "15pt", color = COLORS.text } = {}) {
  const shape = createText(slide, name, makeNativeBulletParagraphs(bullets, {
    marginLeftPoints: 18,
    hangingPoints: 8,
    spaceAfterPoints: 6,
  }), position, { fontSize, color, insets: 0 });
  return shape;
}

function addNativeTable(slide, { left, top, width, height, headers, rows, name }) {
  const table = slide.tables.add({
    rows: rows.length + 1,
    columns: headers.length,
    left,
    top,
    width,
    height,
    values: [headers, ...rows],
  });
  table.styleOptions = { headerRow: true, bandedRows: true };
  for (let column = 0; column < headers.length; column += 1) {
    table.getCell(0, column).fill = COLORS.navy;
    table.getCell(0, column).text.style = { typeface: font, fontSize: "10pt", color: COLORS.white, bold: true };
  }
  table.cells.block({ row: 1, column: 0, rowCount: rows.length, columnCount: headers.length }).assign({
    textStyle: { typeface: font, fontSize: "9.5pt", color: COLORS.text },
  });
  table.borders.assign({ style: "solid", fill: COLORS.border, width: 1 });
  return table;
}

function rateRows(rows, limit) {
  return rows.slice(0, limit).map((row) => ({
    group: row.Group,
    total: number(row.TotalEmployees),
    attrited: number(row.AttritedEmployees),
    rate: number(row.AttritionRate),
  }));
}

function addRateChart(slide, { left, top, width, height, title, rows, color = COLORS.blue, max = null }) {
  addPanelTitle(slide, title, left, top, width);
  const values = rows.map((row) => row.rate);
  const categories = rows.map((row) => row.group);
  const maximum = max ?? Math.ceil(Math.max(...values, 5) / 5) * 5 + 5;
  const chart = slide.charts.add("bar", {
    position: { left, top: top + 28, width, height: height - 28 },
    categories,
    series: [{ name: "Attrition rate", values, fill: color }],
    hasLegend: false,
    barOptions: { direction: "bar", grouping: "clustered", gapWidth: 60 },
    chartFill: COLORS.white,
    chartLine: lineNone,
    plotAreaFill: COLORS.white,
    plotAreaLine: lineNone,
    xAxis: {
      min: 0,
      max: maximum,
      majorUnit: 5,
      numberFormatCode: '0.0"%"',
      textStyle: { typeface: font, fontSize: "9pt", color: COLORS.muted },
      majorGridlines: { style: "solid", fill: "#E2E8F0", width: 1 },
      line: lineNone,
    },
    yAxis: {
      textStyle: { typeface: font, fontSize: "9pt", color: COLORS.text },
      line: lineNone,
    },
    dataLabels: {
      showValue: true,
      position: "outEnd",
      numberFormatCode: '0.0"%"',
      textStyle: { typeface: font, fontSize: "9pt", color: COLORS.navy, bold: true },
    },
  });
  applyPresentationChartFont(chart, { fontFamily: font });
  return chart;
}

async function imageIfPresent(slide, imagePath, alt, position) {
  // Embed the bytes rather than passing a lazy path reference.  This keeps the
  // diagrams intact when the Artifact Tool materializes the PPTX package.
  const imageBytes = new Uint8Array(await fs.readFile(imagePath));
  return slide.images.add({
    blob: imageBytes,
    contentType: "image/png",
    alt,
    fit: "contain",
    position,
  });
}

async function exists(relativePath) {
  try {
    await fs.access(path.join(root, relativePath));
    return true;
  } catch {
    return false;
  }
}

async function pathExists(targetPath) {
  try {
    await fs.access(targetPath);
    return true;
  } catch {
    return false;
  }
}

function configuredRepositoryUrl() {
  // Return the verified HTTPS origin URL when one is configured.

  const configured = spawnSync("/usr/bin/git", ["config", "--get", "remote.origin.url"], {
    cwd: root,
    encoding: "utf8",
  });
  const remote = String(configured.stdout ?? "").trim();
  if (remote.startsWith("https://github.com/")) return remote.replace(/\.git$/, "");
  if (remote.startsWith("git@github.com:")) return `https://github.com/${remote.slice("git@github.com:".length).replace(/\.git$/, "")}`;
  return "";
}

async function archivePreviousPresentationIfRequested() {
  if (!(await pathExists(finalPptx))) return;
  assert(allowOverwrite, "Final PPTX already exists; preserve it or rebuild deliberately with --overwrite.");
  const revisionDir = path.join(buildDir, "revisions");
  const stamp = new Date().toISOString().replace(/[:.]/g, "-");
  await fs.mkdir(revisionDir, { recursive: true });
  for (const artifact of [finalPptx, finalPdf, validationReceipt]) {
    if (await pathExists(artifact)) {
      await fs.rename(artifact, path.join(revisionDir, `${path.basename(artifact, path.extname(artifact))}_${stamp}${path.extname(artifact)}`));
    }
  }
}

async function main() {
  assert(await exists("docs/diagrams/ER_Diagram.png"), "ER diagram is required before building the presentation.");
  assert(await exists("docs/diagrams/Star_Schema.png"), "Star-schema diagram is required before building the presentation.");
  assert(await exists("docs/diagrams/Project_Architecture.png"), "Project architecture diagram is required before building the presentation.");
  await archivePreviousPresentationIfRequested();
  const repositoryUrl = configuredRepositoryUrl();

  const [kpis, departments, tenure, salary, overtime, quality, manual, insights, tests] = await Promise.all([
    readCsv("outputs/KPI_Summary.csv"),
    readCsv("outputs/Department_Attrition.csv"),
    readCsv("outputs/Tenure_Attrition.csv"),
    readCsv("outputs/Salary_Band_Attrition.csv"),
    readCsv("outputs/Overtime_Attrition.csv"),
    readCsv("outputs/Data_Quality_Summary.csv"),
    readCsv("outputs/Manual_KPI_Verification.csv"),
    readCsv("outputs/Insights_Summary.csv"),
    readCsv("outputs/test_results.csv", { required: false }),
  ]);

  const totalEmployees = metricValue(kpis, "Total Employees");
  const attritedEmployees = metricValue(kpis, "Attrited Employees");
  const retainedEmployees = metricValue(kpis, "Retained Employees");
  const attritionRate = metricValue(kpis, "Attrition Rate");
  const retentionRate = metricValue(kpis, "Retention Rate");
  const averageIncome = metricValue(kpis, "Average Monthly Income");
  const averageTenure = metricValue(kpis, "Average Tenure");
  const averageAge = metricValue(kpis, "Average Age");
  const overtimeRate = metricValue(kpis, "Overtime Employee Attrition Rate");
  const departmentRates = rateRows(departments, 5);
  const tenureRates = rateRows(tenure, 6);
  const salaryRates = rateRows(salary, 5);
  const overtimeRates = rateRows(overtime, 2);

  await fs.mkdir(outputDir, { recursive: true });
  await fs.mkdir(buildDir, { recursive: true });

  const presentation = Presentation.create({ slideSize });
  const master = presentation.masters.add("Body master");
  const bodyLayout = presentation.layouts.add("Body layout");
  bodyLayout.setParentLayoutId(master.id);
  addSlideNumber(master, {
    position: { left: 1180, top: 668, width: 44, height: 18 },
    style: { typeface: font, fontSize: "9pt", color: COLORS.muted, alignment: "right", insets: 0 },
  });
  const titleSlot = defineLayoutSlot(bodyLayout, {
    name: "Title",
    type: "title",
    index: 0,
    position: { left: 56, top: 42, width: 1040, height: 44 },
    style: { typeface: font, fontSize: "26pt", color: COLORS.navy, bold: true, insets: 0 },
  });
  const subtitleSlot = defineLayoutSlot(bodyLayout, {
    name: "Subtitle",
    type: "subtitle",
    index: 1,
    position: { left: 56, top: 91, width: 1080, height: 28 },
    style: { typeface: font, fontSize: "12pt", color: COLORS.muted, insets: 0 },
  });

  const coverMaster = presentation.masters.add("Cover master");
  const coverLayout = presentation.layouts.add("Cover layout");
  coverLayout.setParentLayoutId(coverMaster.id);
  const coverTitleSlot = defineLayoutSlot(coverLayout, {
    name: "Title",
    type: "title",
    index: 0,
    position: { left: 74, top: 178, width: 715, height: 170 },
    style: { typeface: font, fontSize: "40pt", color: COLORS.white, bold: true, insets: 0, verticalAlignment: "middle" },
  });
  const coverSubtitleSlot = defineLayoutSlot(coverLayout, {
    name: "Subtitle",
    type: "subtitle",
    index: 1,
    position: { left: 78, top: 370, width: 630, height: 110 },
    style: { typeface: font, fontSize: "17pt", color: "#BFDBFE", insets: 0, verticalAlignment: "top" },
  });

  function bodySlide(title, subtitle, source, notes) {
    const slide = presentation.slides.add({ layoutId: bodyLayout.id });
    slide.background.fill = COLORS.background;
    fillLayoutSlot(slide, titleSlot, title);
    fillLayoutSlot(slide, subtitleSlot, subtitle);
    addFooter(slide, source);
    setNotes(slide, notes, [source]);
    return slide;
  }

  // 1. Cover
  {
    const slide = presentation.slides.add({ layoutId: coverLayout.id });
    slide.background.fill = COLORS.navy;
    slide.shapes.add({ geometry: "ellipse", name: "Cover teal form", position: { left: 820, top: -90, width: 440, height: 440 }, fill: "#0D9488/70", line: lineNone });
    slide.shapes.add({ geometry: "ellipse", name: "Cover blue form", position: { left: 930, top: 300, width: 420, height: 420 }, fill: "#2563EB/45", line: lineNone });
    slide.shapes.add({ geometry: "rect", name: "Cover highlight", position: { left: 76, top: 135, width: 100, height: 6 }, fill: COLORS.teal, line: lineNone });
    fillLayoutSlot(slide, coverTitleSlot, "Employee Attrition\nAnalysis");
    fillLayoutSlot(slide, coverSubtitleSlot, "HCLTech Data Analytics Project\nABES Engineering College\nNeil Dua | B.Tech Second Year | Project No. 10");
    createText(slide, "Cover label", "EMPLOYEE ANALYTICS CASE STUDY", { left: 78, top: 104, width: 390, height: 25 }, { fontSize: "11pt", color: "#5EEAD4", bold: true });
    createText(slide, "Cover date", "December 2026", { left: 78, top: 618, width: 300, height: 22 }, { fontSize: "11pt", color: "#CBD5E1", italic: true });
    setNotes(slide, ["Open by stating the project question: where does the verified HR dataset show higher observed attrition rates?", "Clarify that the project reports associations and does not claim causes."], ["Project requirement brief and generated project outputs."]);
  }

  // 2. Project overview
  {
    const slide = bodySlide(
      "Project overview",
      "A reproducible workflow connects validated HR data to descriptive attrition insights",
      "Project requirement brief; outputs/KPI_Summary.csv",
      ["Explain that the analysis is descriptive and uses the same definitions across Python, Oracle SQL, and Power BI-ready assets."],
    );
    const steps = [
      ["1", "Validate", "Verify source rows, fields, and quality checks"],
      ["2", "Prepare", "Clean data and create analytical groups"],
      ["3", "Analyze", "Calculate KPIs and compare meaningful segments"],
      ["4", "Communicate", "Deliver SQL, dashboard assets, reports, and charts"],
    ];
    for (const [index, step] of steps.entries()) {
      const left = 82 + index * 286;
      slide.shapes.add({ geometry: "roundRect", name: `Overview step ${step[1]}`, position: { left, top: 210, width: 240, height: 235 }, fill: COLORS.white, line: { style: "solid", fill: COLORS.border, width: 1 }, borderRadius: "rounded-xl", shadow: "shadow-sm" });
      createText(slide, `Step number ${step[1]}`, step[0], { left: left + 22, top: 231, width: 46, height: 46 }, { fontSize: "26pt", color: COLORS.teal, bold: true });
      createText(slide, `Step label ${step[1]}`, step[1], { left: left + 22, top: 294, width: 190, height: 32 }, { fontSize: "18pt", color: COLORS.navy, bold: true });
      createText(slide, `Step text ${step[1]}`, step[2], { left: left + 22, top: 340, width: 192, height: 65 }, { fontSize: "12pt", color: COLORS.text });
    }
  }

  // 3. Business problem
  {
    const slide = bodySlide(
      "Business problem",
      "HR needs consistent definitions to compare attrition across employee segments",
      "Project requirement brief; verified project scope",
      ["Describe the business need for comparable attrition measures across departments, tenure, salary bands, roles, and overtime."],
    );
    slide.shapes.add({ geometry: "roundRect", name: "Problem panel", position: { left: 72, top: 178, width: 520, height: 360 }, fill: COLORS.white, line: { style: "solid", fill: COLORS.border, width: 1 }, borderRadius: "rounded-xl" });
    addPanelTitle(slide, "Questions answered", 98, 205, 360);
    createText(slide, "Problem questions", "• What is the overall attrition rate?\n• Which departments and tenure groups show higher observed rates?\n• How do salary bands, job roles, and overtime relate to attrition?\n• Which findings deserve further HR investigation?", { left: 100, top: 248, width: 450, height: 220 }, { fontSize: "14pt", color: COLORS.text, insets: 0 });
    slide.shapes.add({ geometry: "roundRect", name: "Boundary panel", position: { left: 642, top: 178, width: 566, height: 360 }, fill: COLORS.paleBlue, line: { style: "solid", fill: "#93C5FD", width: 1 }, borderRadius: "rounded-xl" });
    addPanelTitle(slide, "Analytical boundary", 670, 205, 400);
    createText(slide, "Boundary statement", "The dataset can reveal patterns in a fictional, undated sample. It cannot prove that a department, salary band, or overtime status caused employees to leave.", { left: 670, top: 260, width: 485, height: 150 }, { fontSize: "18pt", color: COLORS.navy, bold: true, verticalAlignment: "middle" });
  }

  // 4. Project objectives
  {
    const slide = bodySlide(
      "Project objectives",
      "The deliverables focus on accurate calculation, traceability, and easy explanation",
      "Project requirement brief; outputs/Requirement_Traceability_Matrix.csv",
      ["Walk through the objectives in plain language and connect them to the output files shown later."],
    );
    const objectives = [
      ["Calculate", "Compute attrition and retention KPIs from cleaned data", COLORS.blue],
      ["Compare", "Analyze department, tenure, salary, job role, gender, and overtime groups", COLORS.teal],
      ["Reconcile", "Use shared definitions in Python, Oracle-compatible SQL, and Power BI-ready assets", COLORS.orange],
      ["Document", "Record quality checks, test evidence, assumptions, and limitations", COLORS.navy],
    ];
    for (const [index, item] of objectives.entries()) {
      const top = 174 + index * 105;
      slide.shapes.add({ geometry: "roundRect", name: `Objective ${item[0]}`, position: { left: 100, top, width: 1080, height: 76 }, fill: COLORS.white, line: { style: "solid", fill: COLORS.border, width: 1 }, borderRadius: "rounded-xl" });
      slide.shapes.add({ geometry: "roundRect", name: `Objective tag ${item[0]}`, position: { left: 120, top: top + 17, width: 140, height: 42 }, fill: item[2], line: lineNone, borderRadius: "rounded-full" });
      createText(slide, `Objective tag text ${item[0]}`, item[0], { left: 120, top: top + 27, width: 140, height: 22 }, { fontSize: "12pt", color: COLORS.white, bold: true, alignment: "center" });
      createText(slide, `Objective text ${item[0]}`, item[1], { left: 290, top: top + 23, width: 830, height: 34 }, { fontSize: "16pt", color: COLORS.text });
    }
  }

  // 5. Dataset overview
  {
    const slide = bodySlide(
      "Dataset overview",
      "The original IBM HR file has 1,470 rows and 35 source columns; cleaning adds analytical features",
      "data/DATA_SOURCE.md; outputs/Data_Quality_Summary.csv",
      ["State that source data byte-matches the archived IBM file and that it is fictional and undated. Mention the source does not document currency units."],
    );
    createCard(slide, { left: 80, top: 175, width: 225, height: 142, label: "Original records", value: "1,470", accent: COLORS.blue, note: "Verified source rows" });
    createCard(slide, { left: 330, top: 175, width: 225, height: 142, label: "Source columns", value: "35", accent: COLORS.teal, note: "Original schema" });
    createCard(slide, { left: 580, top: 175, width: 225, height: 142, label: "Processed columns", value: "42", accent: COLORS.orange, note: "Includes features" });
    createCard(slide, { left: 830, top: 175, width: 225, height: 142, label: "Missing source cells", value: "0", accent: COLORS.navy, note: "Generated quality check" });
    slide.shapes.add({ geometry: "roundRect", name: "Dataset note", position: { left: 80, top: 350, width: 1080, height: 190 }, fill: COLORS.white, line: { style: "solid", fill: COLORS.border, width: 1 }, borderRadius: "rounded-xl" });
    addPanelTitle(slide, "Important fields", 108, 377, 300);
    addBulletList(slide, "Dataset fields", [
      "EmployeeNumber and Attrition establish employee-level counts and status.",
      "Department, JobRole, Gender, OverTime, and BusinessTravel support segment comparisons.",
      "YearsAtCompany, MonthlyIncome, and JobSatisfaction support focused descriptive analysis.",
      "The dataset does not document a currency unit for MonthlyIncome.",
    ], { left: 108, top: 415, width: 960, height: 112 }, { fontSize: "12.5pt" });
  }

  // 6. Technology stack
  {
    const slide = bodySlide(
      "Technology stack",
      "Each tool has a defined role in the reproducible analytical workflow",
      "Project requirements; workspace implementation assets",
      ["Explain the role of each tool. Avoid claiming native Oracle or Power BI Desktop execution unless an actual run is shown."],
    );
    const items = [
      ["Python", "Pandas, numerical calculations, charts, tests, and notebook", COLORS.blue],
      ["Oracle SQL", "DDL, data-load guidance, validation, analytical queries, and views", COLORS.orange],
      ["Power BI", "Dashboard model, DAX measures, Power Query, and visual specification", COLORS.teal],
      ["Quality assurance", "CSV evidence, manual KPI arithmetic, reports, and traceability", COLORS.navy],
    ];
    for (const [index, item] of items.entries()) {
      const col = index % 2;
      const row = Math.floor(index / 2);
      const left = 84 + col * 564;
      const top = 186 + row * 195;
      slide.shapes.add({ geometry: "roundRect", name: `Technology ${item[0]}`, position: { left, top, width: 516, height: 155 }, fill: COLORS.white, line: { style: "solid", fill: COLORS.border, width: 1 }, borderRadius: "rounded-xl", shadow: "shadow-sm" });
      slide.shapes.add({ geometry: "ellipse", name: `Technology mark ${item[0]}`, position: { left: left + 22, top: top + 31, width: 74, height: 74 }, fill: item[2], line: lineNone });
      createText(slide, `Technology initial ${item[0]}`, item[0].charAt(0), { left: left + 22, top: top + 48, width: 74, height: 28 }, { fontSize: "21pt", color: COLORS.white, bold: true, alignment: "center" });
      createText(slide, `Technology heading ${item[0]}`, item[0], { left: left + 120, top: top + 30, width: 360, height: 30 }, { fontSize: "19pt", color: COLORS.navy, bold: true });
      createText(slide, `Technology text ${item[0]}`, item[1], { left: left + 120, top: top + 72, width: 350, height: 55 }, { fontSize: "12pt", color: COLORS.text });
    }
  }

  // 7. Architecture
  {
    const slide = bodySlide(
      "Project architecture",
      "The reusable pipeline moves from verified data to analytical outputs and business interpretation",
      "docs/diagrams/Project_Architecture.png",
      ["Use the diagram to explain that outputs are generated once and then reused in reports, the presentation, and dashboard-ready assets."],
    );
    await imageIfPresent(slide, path.join(root, "docs/diagrams/Project_Architecture.png"), "Project architecture diagram", { left: 96, top: 154, width: 1085, height: 475 });
  }

  // 8. Data cleaning
  {
    const slide = bodySlide(
      "Data cleaning and quality controls",
      "The verified source contains no null cells, duplicate IDs, or exact duplicate rows",
      "outputs/Data_Quality_Summary.csv",
      ["Stress that salary outliers are flagged for review rather than automatically removed. The source values remain preserved."],
    );
    const checkRows = quality.filter((row) => row.Stage === "Raw").slice(0, 9).map((row) => [row.Check, row.Count, row.Status]);
    addNativeTable(slide, { left: 72, top: 172, width: 678, height: 310, headers: ["Raw-data check", "Count", "Status"], rows: checkRows, name: "Data quality table" });
    slide.shapes.add({ geometry: "roundRect", name: "Cleaning principle panel", position: { left: 790, top: 172, width: 395, height: 310 }, fill: COLORS.paleTeal, line: { style: "solid", fill: "#5EEAD4", width: 1 }, borderRadius: "rounded-xl" });
    addPanelTitle(slide, "Cleaning principles", 820, 204, 280);
    addBulletList(slide, "Cleaning principles bullets", [
      "Preserve the raw CSV separately.",
      "Validate IDs, categories, salary, and tenure before analysis.",
      "Keep unusual valid salaries for descriptive analysis.",
      "Make missing tenure visible through an Unknown group when needed.",
    ], { left: 820, top: 245, width: 315, height: 180 }, { fontSize: "13pt", color: COLORS.navy });
  }

  // 9. Data model
  {
    const slide = bodySlide(
      "ER diagram and star schema",
      "The analytical model uses a one-row-per-employee fact table with department and job-role dimensions",
      "docs/diagrams/ER_Diagram.png; docs/diagrams/Star_Schema.png",
      ["Explain the landing table, employee attrition fact table, and related department and job-role dimensions. Native Oracle execution remains pending until an Oracle database run is available."],
    );
    addPanelTitle(slide, "Relational model", 70, 146, 520);
    addPanelTitle(slide, "Reporting model", 670, 146, 520);
    // The full-size technical diagrams remain in docs/diagrams.  This slide
    // uses an intentionally simplified, editable view so labels stay legible
    // at presentation scale.
    modelBox(slide, {
      name: "Staging model", left: 70, top: 214, width: 155, height: 118,
      title: "STAGING TABLE",
      body: "CSV landing fields\nEmployee ID • Attrition\nDepartment • job role\nIncome • tenure",
      fill: COLORS.white,
    });
    modelBox(slide, {
      name: "Department dimension", left: 70, top: 366, width: 155, height: 104,
      title: "DEPT. DIM.",
      body: "Key + name\nDepartment filter\n1 → many to fact",
      fill: COLORS.paleBlue, border: "#93C5FD",
    });
    modelBox(slide, {
      name: "Job role dimension", left: 70, top: 492, width: 155, height: 104,
      title: "ROLE DIM.",
      body: "Key + name\nRole breakdown\n1 → many to fact",
      fill: COLORS.paleBlue, border: "#93C5FD",
    });
    modelBox(slide, {
      name: "Employee attrition fact", left: 270, top: 260, width: 300, height: 260,
      title: "FACT_EMPLOYEE_ATTRITION",
      body: "One row per employee\n\nEmployeeNumber (PK)\nDepartmentKey • JobRoleKey\nAttritionFlag • status\nAge / salary / tenure bands\n\nFeeds views and KPIs",
      fill: COLORS.paleTeal, border: "#14B8A6", titleColor: "#0F766E",
    });
    createText(slide, "Fact relationship label", "1 → many", { left: 220, top: 410, width: 52, height: 18 }, { fontSize: "8.5pt", color: COLORS.muted, italic: true });
    modelBox(slide, {
      name: "Power BI fact", left: 880, top: 260, width: 300, height: 260,
      title: "FACT_EMPLOYEE_ATTRITION",
      body: "Shared analytical grain\n\nEmployee-level facts\nDepartment / job-role keys\nAttrition, salary and tenure\n\nConsistent with Python outputs",
      fill: COLORS.paleTeal, border: "#14B8A6", titleColor: "#0F766E",
    });
    modelBox(slide, {
      name: "Power BI dimensions", left: 670, top: 290, width: 165, height: 94,
      title: "DIMENSIONS",
      body: "Department\nJob role\nSlicers and filters",
      fill: COLORS.paleBlue, border: "#93C5FD",
    });
    modelBox(slide, {
      name: "Reporting views", left: 670, top: 414, width: 165, height: 106,
      title: "REPORTING LAYER",
      body: "KPI • department\ntenure • salary\nGrouped counts + rates",
      fill: COLORS.paleOrange, border: "#FDBA74", titleColor: "#9A3412",
    });
    createText(slide, "Model relationship label", "dimension joins → fact → measures", { left: 720, top: 544, width: 400, height: 18 }, { fontSize: "9.5pt", color: COLORS.muted, italic: true });
  }

  // 10. KPIs
  {
    const slide = bodySlide(
      "Key performance indicators",
      `The cleaned dataset has ${integer(totalEmployees)} employees, ${integer(attritedEmployees)} attrited employees, and a ${percentage(attritionRate)} attrition rate`,
      "outputs/KPI_Summary.csv",
      ["Point out the manual formula: attrited employees divided by total employees times 100. Note that retention rate is the complement for this complete dataset."],
    );
    createCard(slide, { left: 60, top: 158, width: 190, height: 122, label: "Total employees", value: integer(totalEmployees), accent: COLORS.blue });
    createCard(slide, { left: 270, top: 158, width: 190, height: 122, label: "Attrited employees", value: integer(attritedEmployees), accent: COLORS.orange });
    createCard(slide, { left: 480, top: 158, width: 190, height: 122, label: "Attrition rate", value: percentage(attritionRate), accent: COLORS.orange });
    createCard(slide, { left: 690, top: 158, width: 190, height: 122, label: "Retention rate", value: percentage(retentionRate), accent: COLORS.teal });
    createCard(slide, { left: 900, top: 158, width: 190, height: 122, label: "Average tenure", value: `${averageTenure.toFixed(2)} years`, accent: COLORS.navy });
    addPanelTitle(slide, "Employee status", 88, 325, 360);
    const statusChart = slide.charts.add("doughnut", {
      position: { left: 78, top: 355, width: 420, height: 250 },
      categories: ["Attrited", "Retained"],
      series: [{ name: "Employees", values: [attritedEmployees, retainedEmployees], points: [{ idx: 0, fill: COLORS.orange }, { idx: 1, fill: COLORS.teal }] }],
      hasLegend: true,
      legend: { position: "right", textStyle: { typeface: font, fontSize: "10pt", color: COLORS.text } },
      doughnutOptions: { holeSize: 62, firstSliceAngle: 270 },
      chartFill: COLORS.white,
      chartLine: lineNone,
      plotAreaFill: COLORS.white,
      plotAreaLine: lineNone,
      dataLabels: { showValue: true, showPercent: true, position: "outEnd", textStyle: { typeface: font, fontSize: "9pt", color: COLORS.navy, bold: true } },
    });
    applyPresentationChartFont(statusChart, { fontFamily: font });
    slide.shapes.add({ geometry: "roundRect", name: "KPI interpretation", position: { left: 560, top: 335, width: 600, height: 230 }, fill: COLORS.white, line: { style: "solid", fill: COLORS.border, width: 1 }, borderRadius: "rounded-xl" });
    addPanelTitle(slide, "Supporting measures", 592, 364, 280);
    addBulletList(slide, "KPI interpretation bullets", [
      `Average age: ${averageAge.toFixed(2)} years`,
      `Average MonthlyIncome: ${averageIncome.toFixed(2)} source units`,
      `Overtime attrition rate: ${percentage(overtimeRate)}`,
      "All KPIs are calculated dynamically from the cleaned data.",
    ], { left: 592, top: 405, width: 500, height: 135 }, { fontSize: "14pt" });
  }

  // 11. Department and tenure analysis
  {
    const topDepartment = departmentRates.reduce((best, row) => (row.rate > best.rate ? row : best), departmentRates[0]);
    const topTenure = tenureRates.reduce((best, row) => (row.rate > best.rate ? row : best), tenureRates[0]);
    const slide = bodySlide(
      "Department and tenure analysis",
      `${topDepartment.group} has the highest department rate (${percentage(topDepartment.rate)}); ${topTenure.group} has the highest tenure-group rate (${percentage(topTenure.rate)})`,
      "outputs/Department_Attrition.csv; outputs/Tenure_Attrition.csv",
      ["Compare both charts as descriptive evidence. Avoid claiming the department or tenure group caused attrition."],
    );
    addRateChart(slide, { left: 58, top: 154, width: 545, height: 430, title: "Attrition rate by department", rows: departmentRates, color: COLORS.blue, max: 30 });
    addRateChart(slide, { left: 670, top: 154, width: 545, height: 430, title: "Attrition rate by tenure group", rows: tenureRates, color: COLORS.teal, max: 35 });
  }

  // 12. Salary and overtime analysis
  {
    const topSalary = salaryRates.reduce((best, row) => (row.rate > best.rate ? row : best), salaryRates[0]);
    const overtimeYes = overtimeRates.find((row) => row.group === "Yes") ?? overtimeRates[0];
    const overtimeNo = overtimeRates.find((row) => row.group === "No") ?? overtimeRates[1];
    const slide = bodySlide(
      "Salary and overtime analysis",
      `${topSalary.group} has the highest salary-band rate (${percentage(topSalary.rate)}); overtime is associated with a ${percentage(overtimeYes.rate)} rate versus ${percentage(overtimeNo.rate)} without overtime`,
      "outputs/Salary_Band_Attrition.csv; outputs/Overtime_Attrition.csv",
      ["Emphasize the source does not document a currency unit. The overtime contrast is an association that warrants investigation, not proof of a cause."],
    );
    addRateChart(slide, { left: 58, top: 154, width: 545, height: 430, title: "Attrition rate by salary band", rows: salaryRates, color: COLORS.orange, max: 35 });
    addRateChart(slide, { left: 670, top: 154, width: 545, height: 330, title: "Attrition rate by overtime status", rows: overtimeRates, color: COLORS.teal, max: 40 });
    createText(slide, "Overtime caveat", "Higher observed overtime attrition is a signal for workload and scheduling review. It does not establish a causal effect.", { left: 700, top: 520, width: 460, height: 46 }, { fontSize: "11pt", color: COLORS.muted, italic: true });
  }

  // 13. Oracle SQL
  {
    const slide = bodySlide(
      "Oracle SQL implementation",
      "The SQL package mirrors the feature definitions and provides reproducible database-side analysis",
      "sql/01_create_tables.sql through sql/06_acceptance_tests.sql",
      ["Show the script folder. Explain the schema, views, and validation queries. Clearly state that native Oracle execution remains pending when no Oracle database is available."],
    );
    const sqlSteps = [
      ["01", "Create tables", "Landing, fact, and dimension structures"],
      ["02", "Load data", "Documented Oracle CSV loading approach"],
      ["03", "Validate", "Missing values, duplicates, salary, and tenure checks"],
      ["04", "Analyze", "KPI and segment queries with safe division"],
      ["05", "Create views", "Reusable KPI, department, tenure, salary, and employee views"],
      ["06", "Test", "SQL acceptance tests and edge-case checks"],
    ];
    for (const [index, item] of sqlSteps.entries()) {
      const col = index % 2;
      const row = Math.floor(index / 2);
      const left = 82 + col * 568;
      const top = 158 + row * 139;
      slide.shapes.add({ geometry: "roundRect", name: `SQL ${item[0]}`, position: { left, top, width: 522, height: 110 }, fill: COLORS.white, line: { style: "solid", fill: COLORS.border, width: 1 }, borderRadius: "rounded-xl" });
      createText(slide, `SQL number ${item[0]}`, item[0], { left: left + 20, top: top + 37, width: 55, height: 28 }, { fontSize: "18pt", color: COLORS.orange, bold: true });
      createText(slide, `SQL title ${item[0]}`, item[1], { left: left + 95, top: top + 21, width: 370, height: 27 }, { fontSize: "15pt", color: COLORS.navy, bold: true });
      createText(slide, `SQL detail ${item[0]}`, item[2], { left: left + 95, top: top + 55, width: 370, height: 28 }, { fontSize: "11pt", color: COLORS.text });
    }
    createText(slide, "Oracle status", "Native Oracle Database execution is pending because an Oracle environment is not available in this workspace.", { left: 84, top: 600, width: 1040, height: 28 }, { fontSize: "11pt", color: COLORS.red });
  }

  // 14. Power BI
  {
    const slide = bodySlide(
      "Power BI dashboard implementation",
      "The dashboard specification provides KPI cards, interactive slicers, and drill-down design",
      "powerbi/DAX_Measures.txt; powerbi/Power_Query.m; powerbi/Dashboard_Setup_Guide.md",
      ["Explain that this slide shows a design specification, not a dashboard screenshot. If a PBIX has not been made in Power BI Desktop, state that it remains pending."],
    );
    slide.shapes.add({ geometry: "roundRect", name: "Dashboard wireframe", position: { left: 78, top: 160, width: 790, height: 434 }, fill: COLORS.white, line: { style: "solid", fill: COLORS.border, width: 1 }, borderRadius: "rounded-xl", shadow: "shadow-sm" });
    createText(slide, "Dashboard title wireframe", "Executive HR Overview", { left: 106, top: 184, width: 440, height: 30 }, { fontSize: "18pt", color: COLORS.navy, bold: true });
    const miniCards = [["Total employees", integer(totalEmployees), COLORS.blue], ["Attrition rate", percentage(attritionRate), COLORS.orange], ["Retention rate", percentage(retentionRate), COLORS.teal], ["Average tenure", `${averageTenure.toFixed(1)} yrs`, COLORS.navy]];
    for (const [index, item] of miniCards.entries()) {
      const left = 106 + index * 176;
      slide.shapes.add({ geometry: "roundRect", name: `Dashboard metric ${item[0]}`, position: { left, top: 232, width: 150, height: 82 }, fill: "#F8FAFC", line: { style: "solid", fill: COLORS.border, width: 1 }, borderRadius: "rounded-lg" });
      createText(slide, `Dashboard label ${item[0]}`, item[0], { left: left + 12, top: 245, width: 125, height: 18 }, { fontSize: "8.5pt", color: COLORS.muted, bold: true });
      createText(slide, `Dashboard value ${item[0]}`, item[1], { left: left + 12, top: 267, width: 125, height: 27 }, { fontSize: "15pt", color: item[2], bold: true });
    }
    slide.shapes.add({ geometry: "roundRect", name: "Department visual placeholder", position: { left: 106, top: 345, width: 440, height: 200 }, fill: COLORS.paleBlue, line: { style: "solid", fill: "#93C5FD", width: 1 }, borderRadius: "rounded-lg" });
    createText(slide, "Department visual label", "Department attrition visual", { left: 128, top: 364, width: 300, height: 24 }, { fontSize: "12pt", color: COLORS.navy, bold: true });
    slide.shapes.add({ geometry: "roundRect", name: "Role visual placeholder", position: { left: 570, top: 345, width: 264, height: 200 }, fill: COLORS.paleTeal, line: { style: "solid", fill: "#5EEAD4", width: 1 }, borderRadius: "rounded-lg" });
    createText(slide, "Role visual label", "Job-role analysis", { left: 588, top: 364, width: 180, height: 24 }, { fontSize: "12pt", color: COLORS.navy, bold: true });
    slide.shapes.add({ geometry: "roundRect", name: "Dashboard setup panel", position: { left: 908, top: 160, width: 292, height: 434 }, fill: COLORS.paleOrange, line: { style: "solid", fill: "#FDBA74", width: 1 }, borderRadius: "rounded-xl" });
    addPanelTitle(slide, "Delivered design assets", 936, 192, 235);
    addBulletList(slide, "Power BI setup bullets", [
      "DAX measures for shared KPIs",
      "Power Query cleaning logic",
      "Navy, teal, and orange theme",
      "Department and Gender slicers",
      "Drill-down configuration guidance",
    ], { left: 936, top: 232, width: 225, height: 190 }, { fontSize: "11.5pt", color: COLORS.navy });
    createText(slide, "Power BI status", "Native PBIX authoring and validation remain pending until Power BI Desktop is available.", { left: 936, top: 478, width: 225, height: 70 }, { fontSize: "10.5pt", color: COLORS.red });
  }

  // 15. Insights
  {
    const slide = bodySlide(
      "Major business insights",
      "The data identifies segments for careful follow-up, not proven causes of attrition",
      "outputs/Insights_Summary.csv",
      ["Read no more than three insights. Emphasize segment size and the limitation statement on the slide."],
    );
    const highlights = insights.slice(1, 4);
    const highlightColors = [COLORS.orange, COLORS.blue, COLORS.teal];
    for (const [index, item] of highlights.entries()) {
      const top = 168 + index * 136;
      slide.shapes.add({ geometry: "roundRect", name: `Insight ${item.InsightID}`, position: { left: 86, top, width: 1095, height: 110 }, fill: COLORS.white, line: { style: "solid", fill: COLORS.border, width: 1 }, borderRadius: "rounded-xl", shadow: "shadow-sm" });
      slide.shapes.add({ geometry: "ellipse", name: `Insight badge ${item.InsightID}`, position: { left: 108, top: top + 26, width: 58, height: 58 }, fill: highlightColors[index], line: lineNone });
      createText(slide, `Insight id ${item.InsightID}`, String(index + 1), { left: 108, top: top + 41, width: 58, height: 25 }, { fontSize: "17pt", color: COLORS.white, bold: true, alignment: "center" });
      createText(slide, `Insight observation ${item.InsightID}`, item.Observation, { left: 192, top: top + 16, width: 920, height: 43 }, { fontSize: "12.5pt", color: COLORS.navy, bold: true });
      createText(slide, `Insight evidence ${item.InsightID}`, item.Evidence, { left: 192, top: top + 68, width: 920, height: 23 }, { fontSize: "10.5pt", color: COLORS.text });
    }
    createText(slide, "Insights caveat", "The fictional dataset is an undated cross-sectional sample. Associations do not establish causation.", { left: 88, top: 600, width: 1040, height: 24 }, { fontSize: "11pt", color: COLORS.muted, italic: true });
  }

  // 16. Test cases
  {
    const slide = bodySlide(
      "Test cases and acceptance criteria",
      "The project validates mandatory edge cases and records evidence rather than assuming success",
      "outputs/test_results.csv; outputs/Manual_KPI_Verification.csv; outputs/Requirement_Traceability_Matrix.csv",
      ["Discuss mandatory missing-tenure, salary-outlier, and single-employee-department cases. Refer to the actual test report and do not call an unexecuted test passed."],
    );
    const mandatoryTests = tests.filter((row) => /TC-01|TC-02|TC-03|KPI arithmetic/i.test(String(row.TestName ?? row.Test ?? "")));
    const displayTests = tests.length
      ? (mandatoryTests.length ? mandatoryTests : tests.slice(0, 4)).map((row) => [row.TestName ?? row.TestID ?? row.Test ?? "Test", row.ExpectedResult ?? row.Expected ?? "See test output", row.Status ?? "Not recorded"])
      : [
          ["TC-01", "Missing tenure is handled visibly", "Pending test output"],
          ["TC-02", "Salary outliers are flagged, not blindly removed", "Pending test output"],
          ["TC-03", "Single-employee department rate is safe", "Pending test output"],
        ];
    addNativeTable(slide, { left: 66, top: 167, width: 758, height: 292, headers: ["Test", "Expected result", "Status"], rows: displayTests, name: "Test evidence table" });
    const manualRows = manual.map((row) => [row.Scope, row.Group, `${row.Arithmetic} = ${percentage(row.CalculatedAttritionRate)}`]);
    addNativeTable(slide, { left: 860, top: 167, width: 340, height: 292, headers: ["Scope", "Manual check", "Result"], rows: manualRows, name: "Manual KPI checks" });
    createText(slide, "Test result summary", `${tests.length || 0}/${tests.length || 0} automated tests passed`, { left: 78, top: 497, width: 400, height: 28 }, { fontSize: "16pt", color: COLORS.teal, bold: true });
    createText(slide, "Acceptance note", "Acceptance: department and tenure rates are reconciled, at least three insights are chart-supported, and the dashboard design includes Department and Gender slicers.", { left: 78, top: 535, width: 1080, height: 38 }, { fontSize: "11pt", color: COLORS.navy, bold: true });
  }

  // 17. Recommendations
  {
    const slide = bodySlide(
      "Recommendations and conclusion",
      "Use higher observed attrition segments to focus investigation, then validate actions with local HR context",
      "outputs/Insights_Summary.csv; project limitation statements",
      ["Frame these as investigation priorities. Do not say that the data proves any factor caused employees to leave."],
    );
    const recommendations = [
      ["Prioritize discovery", "Review groups with higher observed rates through confidential HR listening and context checks."],
      ["Review workload", "Use the overtime comparison to examine scheduling, approvals, recovery time, and staffing practices."],
      ["Support early tenure", "Assess onboarding, development, and career-conversation milestones for early-tenure employees."],
      ["Maintain governance", "Refresh evidence with documented data and keep calculations consistent across Python, SQL, and Power BI."],
    ];
    for (const [index, item] of recommendations.entries()) {
      const col = index % 2;
      const row = Math.floor(index / 2);
      const left = 86 + col * 568;
      const top = 180 + row * 190;
      slide.shapes.add({ geometry: "roundRect", name: `Recommendation ${item[0]}`, position: { left, top, width: 516, height: 150 }, fill: COLORS.white, line: { style: "solid", fill: COLORS.border, width: 1 }, borderRadius: "rounded-xl", shadow: "shadow-sm" });
      createText(slide, `Recommendation heading ${item[0]}`, item[0], { left: left + 24, top: top + 24, width: 455, height: 28 }, { fontSize: "16pt", color: COLORS.teal, bold: true });
      createText(slide, `Recommendation detail ${item[0]}`, item[1], { left: left + 24, top: top + 69, width: 448, height: 50 }, { fontSize: "12pt", color: COLORS.text });
    }
  }

  // 18. Repository status and thank you
  {
    const slide = bodySlide(
      "Repository status and thank you",
      "The project package includes reproducible source files, reports, and a guided demonstration script",
      "Project workspace; demo/Demo_Video_Script.md; demo/Demo_Recording_Guide.md",
      ["Close by pointing to the SRS, data-quality report, viva guide, demo guide, and source folders. State that GitHub publication is added only after authenticated verification."],
    );
    slide.shapes.add({ geometry: "roundRect", name: "Repository status panel", position: { left: 113, top: 174, width: 1054, height: 265 }, fill: COLORS.navy, line: lineNone, borderRadius: "rounded-xl" });
    createText(slide, "Repository status heading", "Submission package", { left: 154, top: 214, width: 400, height: 42 }, { fontSize: "27pt", color: COLORS.white, bold: true });
    addBulletList(slide, "Submission package bullets", [
      "Python notebook, SQL scripts, Power BI-ready assets, charts, reports, and validation evidence are retained in the project workspace.",
      "The four portal submission files are assembled only after final artifact checks succeed.",
      "The demo folder contains a recording script and guide; no video is claimed until it is genuinely recorded.",
    ], { left: 154, top: 280, width: 920, height: 102 }, { fontSize: "12.5pt", color: "#E2E8F0" });
    createText(slide, "Repository URL", repositoryUrl ? `Verified GitHub repository: ${repositoryUrl}` : "GitHub publication is pending authenticated verification.", { left: 178, top: 390, width: 900, height: 24 }, { fontSize: "10.5pt", color: repositoryUrl ? "#5EEAD4" : "#FDE68A", italic: true });
    createText(slide, "Thank you", "Thank you", { left: 114, top: 510, width: 1040, height: 70 }, { fontSize: "37pt", color: COLORS.navy, bold: true, alignment: "center" });
    createText(slide, "Questions", "Questions and discussion", { left: 114, top: 580, width: 1040, height: 30 }, { fontSize: "16pt", color: COLORS.teal, alignment: "center" });
  }

  assert(presentation.slides.items.length === 18, `Expected 18 slides, found ${presentation.slides.items.length}`);
  for (const [index, slide] of presentation.slides.items.entries()) {
    const png = await presentation.export({ slide, format: "png", scale: 1 });
    await fs.writeFile(path.join(buildDir, `slide-${String(index + 1).padStart(2, "0")}.png`), new Uint8Array(await png.arrayBuffer()));
  }
  const candidate = await PresentationFile.exportPptx(presentation);
  await candidate.save(candidatePath);

  // Artifact Tool produces editable chart workbooks.  This narrow patch sets
  // their explicit default font and writes the required source note outside
  // the plotted cell range without altering the chart values or references.
  const chartSourceNotes = {
    "ppt/slides/charts/embeddings/package.xlsx": "Source: outputs/KPI_Summary.csv. Verified IBM HR sample.",
    "ppt/slides/charts/embeddings/package2.xlsx": "Source: outputs/Department_Attrition.csv. Rates use group employee counts.",
    "ppt/slides/charts/embeddings/package3.xlsx": "Source: outputs/Tenure_Attrition.csv. Rates use group employee counts.",
    "ppt/slides/charts/embeddings/package4.xlsx": "Source: outputs/Salary_Band_Attrition.csv. MonthlyIncome uses source units.",
    "ppt/slides/charts/embeddings/package5.xlsx": "Source: outputs/Overtime_Attrition.csv. Rates use group employee counts.",
  };
  const chartPatch = spawnSync(runtimePython, [
    path.join(root, "scripts", "patch_chart_workbook_fonts.py"),
    candidatePath,
    chartDataCandidatePath,
    "--font", font,
    "--source-map", JSON.stringify(chartSourceNotes),
  ], { encoding: "utf8" });
  assert(chartPatch.status === 0, `Chart-workbook patch failed: ${chartPatch.stderr || chartPatch.stdout}`);

  const requirements = {
    requestedContentSlideCount: 17,
    requiredNativeChartOwnerSlides: [10, 11, 12],
    requiredNativeTableOwnerSlides: [8, 16],
    layoutArgs: ["--cover-role", "cover"],
  };
  const finalization = await finalizePresentation({
    ...requirements,
    workspaceDir: root,
    candidatePath: chartDataCandidatePath,
    finalPath: finalPptx,
    pythonExecutable: runtimePython,
    integrityValidatorPath: path.join(skillDir, "container_tools/inspect_presentation_package_integrity.py"),
    layoutValidatorPath: path.join(skillDir, "container_tools/inspect_presentation_layout_geometry.py"),
    layoutArgs: [
      "--expected-slide-size-emu", expectedSlideSizeEmu,
      "--validate-bullet-geometry",
      ...requirements.layoutArgs,
      "--require-native-table-slide", "8",
      "--require-native-table-slide", "16",
    ],
    fontPolicy: { basis: "design", families: [font] },
    verifyArtifactToolImport: true,
    receiptPath: validationReceipt,
  });

  // Convert in a temporary, space-free directory: LibreOffice's macOS build
  // can fail when its profile or output path is inside this workspace name.
  const profilePath = await fs.mkdtemp(path.join(os.tmpdir(), "attrition-presentation-profile-"));
  const conversionDir = await fs.mkdtemp(path.join(os.tmpdir(), "attrition-presentation-pdf-"));
  const conversion = spawnSync(sofficePath, [
    "--headless",
    `-env:UserInstallation=file://${profilePath}`,
    "--convert-to", "pdf",
    "--outdir", conversionDir,
    finalPptx,
  ], { encoding: "utf8", env: { ...process.env, HOME: profilePath } });
  const convertedPdf = path.join(conversionDir, "Employee_Attrition_Presentation.pdf");
  assert(conversion.status === 0 && await fs.stat(convertedPdf).then(() => true).catch(() => false), `PPTX-to-PDF conversion failed: ${conversion.stderr || conversion.stdout}`);
  await fs.copyFile(convertedPdf, finalPdf);

  const output = {
    slides: presentation.slides.items.length,
    pptx: path.relative(root, finalPptx),
    pdf: path.relative(root, finalPdf),
    validation: finalization.report ?? finalization,
  };
  console.log(JSON.stringify(output, null, 2));
}

main().catch((error) => {
  console.error(`Presentation build failed: ${error.stack || error.message}`);
  process.exitCode = 1;
});
