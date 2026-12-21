const fs = require("fs");
const src = fs.readFileSync(process.argv[2], "utf8");
const sheets = {};
function sheet(values, formats) {
  return {
    getUsedRange: () => values ? {
      getValues: () => values, getNumberFormats: () => formats,
      getRowIndex: () => 1 } : undefined,
    getRange: () => ({ setNumberFormat() {}, setValues(v) { this.v = v; out.rows = v; } }),
    delete() {}, activate() {} };
}
const out = {};
const long = "x".repeat(65000);
sheets["CodeGen"] = sheet(
  [["Incident tracker", "", ""], ["Incident No", "Opened", "Details"],
   [1, 46000, "short"], ["", "", ""], [2, 46000.5, long]],
  [["@", "@", "@"], ["@", "@", "@"], ["0", "yyyy-mm-dd", "@"],
   ["@", "@", "@"], ["0", "m/d/yyyy h:mm", "@"]]);
const wb = { getWorksheet: n => sheets[n], addWorksheet: n => sheets[n] = sheet(null) };
new Function("workbook", src + "\nmain(workbook);")(wb);
const joined = [];
for (const [a, b] of out.rows) { if (b === "cont") joined[joined.length - 1] += a; else joined.push(a); }
const recs = joined.map(l => JSON.parse(l));
console.log(recs.map(r => JSON.stringify(r).slice(0, 110)).join("\n"));
console.log("rows", out.rows.length, "long ok", recs[2].Details === long);
