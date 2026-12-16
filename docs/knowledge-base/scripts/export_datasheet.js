#!/usr/bin/env node
/**
 * export_datasheet.js — dump the official TOTK Data Spreadsheet (.xlsx)
 * into per-sheet CSVs under docs/knowledge-base/datasets/datasheet/.
 *
 * Usage: node docs/knowledge-base/scripts/export_datasheet.js [xlsx_path] [out_dir]
 * Defaults: docs/game-data Data Spreadsheet -> docs/knowledge-base/datasets/datasheet
 *
 * The xlsx module is borrowed from tools/tkvsc-aicli-bridge/node_modules
 * (committed lockfile dependency, no global install needed).
 *
 * NOTE: the bundled spreadsheet is v1.4.0 while the test target is v1.2.1.
 * Cross-check version-sensitive values against the 1.2.1 dump before use.
 */
const path = require("path");
const fs = require("fs");
const REPO = path.join(__dirname, "..", "..", "..");
const X = require(path.join(REPO, "tools", "tkvsc-aicli-bridge", "node_modules", "xlsx"));

const xlsxPath = process.argv[2] ||
  path.join(REPO, "docs", "game-data",
    "Data Spreadsheet for Tears of the Kingdom (1.4.0).xlsx");
const outDir = process.argv[3] ||
  path.join(REPO, "docs", "knowledge-base", "datasets", "datasheet");

fs.mkdirSync(outDir, { recursive: true });
const wb = X.readFile(xlsxPath);
let n = 0;
for (const name of wb.SheetNames) {
  const ws = wb.Sheets[name];
  const csv = X.utils.sheet_to_csv(ws);
  const safe = name.replace(/[^\w.-]+/g, "_");
  fs.writeFileSync(path.join(outDir, `${safe}.csv`), csv, "utf8");
  n++;
}
console.log(`exported ${n} sheets -> ${outDir}`);
