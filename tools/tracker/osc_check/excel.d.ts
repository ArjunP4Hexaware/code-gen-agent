declare namespace ExcelScript {
  interface Range {
    getValues(): (string | number | boolean)[][];
    getNumberFormats(): string[][];
    getRowIndex(): number;
    setNumberFormat(f: string): void;
    setValues(v: (string | number | boolean)[][]): void;
  }
  interface Worksheet {
    getUsedRange(valuesOnly?: boolean): Range | undefined;
    getRange(a: string): Range;
    delete(): void;
    activate(): void;
  }
  interface Workbook {
    getWorksheet(n: string): Worksheet | undefined;
    addWorksheet(n: string): Worksheet;
  }
}
declare const console: { log(...a: unknown[]): void };
