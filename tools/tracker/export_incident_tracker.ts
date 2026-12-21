/*
 * Office Script: export the AI Agent incident tracker as JSON lines.
 *
 * Graph is refused from the coding container (Conditional Access),
 * so Soham runs this in Excel on AI_Agent_Incident_tracker.xlsx:
 * Automate -> New Script -> paste over the sample -> Save -> Run.
 *
 * READ-ONLY on the tracker: it only (re)creates a sheet _JSON_EXPORT.
 * _JSON_EXPORT column A, one JSON object per line:
 *   {"_sheet", "_header_row", "_columns": [...]}  per exported sheet
 *   {"_sheet", "_row": <Excel row>, "<header>": <value>, ...}
 *     (empty cells left out; dates as ISO yyyy-mm-dd[Thh:mm:ssZ])
 *   {"_end": true, "records": <n>}                 last line
 * A line too long for one cell is split across rows; column B says
 * "cont" on each continuation row - join it to the row above.
 *
 * To copy: click A1 of _JSON_EXPORT, Ctrl+Shift+Down, Ctrl+C, paste
 * into the chat. The next run replaces the sheet; delete it after.
 * Client text: pasted into the chat only, never committed.
 * Every line stays under 72 characters (a copied soft wrap would
 * split a string - tools/tracker/README.md).
 */
function main(workbook: ExcelScript.Workbook) {
  // the sheets to export; add more names to export them too
  const SHEETS: string[] = ["CodeGen"];
  const OUT = "_JSON_EXPORT";
  // under Excel's 32,767-character cell limit
  const CHUNK = 30000;

  const lines: string[] = [];
  let records = 0;

  for (const name of SHEETS) {
    const ws = workbook.getWorksheet(name);
    if (!ws) {
      lines.push(JSON.stringify(
        { _sheet: name, _error: "sheet not found" }));
      continue;
    }
    const used = ws.getUsedRange(true);
    if (!used) {
      lines.push(JSON.stringify(
        { _sheet: name, _error: "sheet is empty" }));
      continue;
    }
    const values = used.getValues();
    const formats = used.getNumberFormats();
    const top = used.getRowIndex();
    // the header = the first row with 2+ filled cells. Office
    // Scripts: a callback is an arrow written in place, never a
    // function passed by name (row.filter(isFilled) fails)
    const h = values.findIndex(
      row => row.filter(v => isFilled(v)).length >= 2);
    if (h < 0) {
      lines.push(JSON.stringify(
        { _sheet: name, _error: "no header row found" }));
      continue;
    }
    const seen: { [k: string]: number } = {};
    const headers = values[h].map((v, i) => {
      let key = String(v).replace(/\s+/g, " ").trim();
      if (!key) key = `col_${i + 1}`;
      if (seen[key] !== undefined) {
        seen[key] += 1;
        key = `${key} (${seen[key]})`;
      } else {
        seen[key] = 1;
      }
      return key;
    });
    lines.push(JSON.stringify({
      _sheet: name, _header_row: top + h + 1, _columns: headers
    }));

    for (let r = h + 1; r < values.length; r++) {
      const row = values[r];
      if (!row.some(v => isFilled(v))) continue;
      const rec: { [k: string]: string | number | boolean } =
        { _sheet: name, _row: top + r + 1 };
      for (let c = 0; c < headers.length; c++) {
        const v = row[c];
        if (!isFilled(v)) continue;
        const dated = typeof v === "number"
          && isDateFormat(formats[r][c]);
        rec[headers[c]] = dated ? serialToIso(v as number) : v;
      }
      lines.push(JSON.stringify(rec));
      records += 1;
    }
  }
  lines.push(JSON.stringify({ _end: true, records: records }));

  // split long lines into continuation rows
  const rows: string[][] = [];
  for (const line of lines) {
    for (let i = 0; i < line.length; i += CHUNK) {
      rows.push([line.slice(i, i + CHUNK), i === 0 ? "" : "cont"]);
    }
  }

  const old = workbook.getWorksheet(OUT);
  if (old) old.delete();
  const out = workbook.addWorksheet(OUT);
  const target = out.getRange(`A1:B${rows.length}`);
  // text: Excel must not reinterpret the JSON
  target.setNumberFormat("@");
  target.setValues(rows);
  out.activate();
  const from = SHEETS.join(", ");
  console.log(`${records} record(s) from ${from} -> ${OUT}`
    + ` (${rows.length} row(s))`);
}

/* A cell that holds something (not blank). */
function isFilled(v: string | number | boolean): boolean {
  return v !== "" && v !== null && v !== undefined;
}

/* A number format that shows a date / time (quoted text and
   [..] sections ignored). */
function isDateFormat(fmt: string): boolean {
  if (!fmt) return false;
  const bare = String(fmt).replace(/"[^"]*"/g, "")
    .replace(/\[[^\]]*\]/g, "");
  return /[dyhs]/i.test(bare) || /m{3,}/i.test(bare);
}

/* Excel serial date (1900 system) -> ISO; whole days ->
   yyyy-mm-dd. */
function serialToIso(serial: number): string {
  const ms = Math.round((serial - 25569) * 86400 * 1000);
  const iso = new Date(ms).toISOString();
  if (Number.isInteger(serial)) return iso.slice(0, 10);
  return iso.replace(/\.\d{3}Z$/, "Z");
}
