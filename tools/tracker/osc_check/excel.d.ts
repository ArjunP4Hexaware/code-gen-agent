declare namespace ExcelScript {
  enum RangeCopyType { all, formulas, values, formats }
  interface Range {
    getValues(): (string | number | boolean)[][];
    getNumberFormats(): string[][];
    getRowIndex(): number;
    getColumnIndex(): number;
    copyFrom(source: Range, type?: RangeCopyType): void;
    setNumberFormat(f: string): void;
    setValue(v: string | number | boolean): void;
    getEntireRow(): Range;
    setRowHidden(hidden: boolean): void;
    setValues(v: (string | number | boolean)[][]): void;
  }
  interface Worksheet {
    getUsedRange(valuesOnly?: boolean): Range | undefined;
    getRange(a: string): Range;
    getCell(row: number, col: number): Range;
    getRangeByIndexes(row: number, col: number, rows: number,
                      cols: number): Range;
    delete(): void;
    activate(): void;
  }
  interface Workbook {
    getWorksheet(n: string): Worksheet | undefined;
    addWorksheet(n: string): Worksheet;
  }
}
declare const console: { log(...a: unknown[]): void };
