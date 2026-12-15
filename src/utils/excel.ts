import ExcelJS from 'exceljs';

export interface ExcelValue {
  /** Số dòng trong Excel (bắt đầu từ 1). */
  row: number;
  /** Giá trị ô, giữ nguyên khoảng trắng như trong file. */
  value: string;
  /** Giá trị ô ở cột phụ cùng dòng (nếu có yêu cầu), vd. mã chứng từ ở cột B. */
  extra?: string;
}

/**
 * Đọc một cột của một sheet, bỏ qua ô trống.
 * @param sheet số thứ tự sheet (bắt đầu từ 1) hoặc tên sheet
 * @param column chữ cái cột, vd. "A"
 * @param extraColumn cột phụ đọc kèm cùng dòng, vd. "B"
 */
export async function readColumn(
  filePath: string,
  sheet: number | string,
  column: string,
  extraColumn?: string,
): Promise<ExcelValue[]> {
  const workbook = new ExcelJS.Workbook();
  await workbook.xlsx.readFile(filePath);
  const worksheet = typeof sheet === 'number' ? workbook.worksheets[sheet - 1] : workbook.getWorksheet(sheet);
  if (!worksheet) {
    throw new Error(`Không thấy sheet "${sheet}" trong file ${filePath}`);
  }
  const values: ExcelValue[] = [];
  worksheet.eachRow({ includeEmpty: false }, (row, rowNumber) => {
    const text = row.getCell(column).text;
    if (text.trim()) {
      values.push({ row: rowNumber, value: text, extra: extraColumn ? row.getCell(extraColumn).text : undefined });
    }
  });
  return values;
}
