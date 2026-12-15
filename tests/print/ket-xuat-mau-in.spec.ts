import fs from 'node:fs';
import path from 'node:path';
import { test } from '../../src/fixtures/test';
import { ExportPage, exportFormats, type ExportFormat } from '../../src/pages/ExportPage';
import { MainWindowPage } from '../../src/pages/MainWindowPage';
import { PrintPreviewPage } from '../../src/pages/PrintPreviewPage';
import { readColumn, type ExcelValue } from '../../src/utils/excel';
import { slug, timestamp } from '../../src/utils/text';

/**
 * Mở hàng loạt chứng từ trên BRAVO web, bấm Ctrl+F3 để vào màn mẫu in, rồi với từng tab mẫu in
 * chọn Báo cáo >> Kết xuất và kết xuất ra Word (.docx) và PDF (.pdf).
 * Danh sách chứng từ lấy từ cột B (mã chứng từ, vd. PT) Sheet3 file Excel.
 * Thông tin đăng nhập lấy từ file .env (BASE_URL, BRAVO_USERNAME, BRAVO_PASSWORD, BRAVO_CONNECTION, BRAVO_BRANCH).
 *
 * Tùy chỉnh bằng biến môi trường (hoặc .env):
 *   KET_XUAT_EXCEL    đường dẫn file Excel           (mặc định D:\Anh_Test_Render\Groupincolumn.xlsx)
 *   KET_XUAT_SHEET    số thứ tự hoặc tên sheet       (mặc định 3)
 *   KET_XUAT_COL      cột chứa mã chứng từ           (mặc định B)
 *   KET_XUAT_NAME_COL cột tên chứng từ, ghi vào báo cáo (mặc định A)
 *   KET_XUAT_FORMATS  định dạng, cách nhau dấu phẩy  (mặc định word,pdf)
 *   KET_XUAT_ALL_TABS 1 = kết xuất mọi tab mẫu in, 0 = chỉ tab đang mở (mặc định 1)
 *   KET_XUAT_START    bắt đầu từ mục thứ mấy          (mặc định 1)
 *   KET_XUAT_LIMIT    số mục chạy (0 = tất cả)        (mặc định 0)
 *   KET_XUAT_OUT      thư mục lưu file                (mặc định D:\Anh_Test_Render)
 *
 * Kết quả: <OUT>\Export_Run_<yyyyMMdd_HHmmss>\<STT>_<mã>\NN_<tên tab>.docx|.pdf và ket_qua.csv.
 */
const EXCEL = process.env.KET_XUAT_EXCEL || 'D:\\Anh_Test_Render\\Groupincolumn.xlsx';
const SHEET_RAW = process.env.KET_XUAT_SHEET || '3';
const SHEET: number | string = /^\d+$/.test(SHEET_RAW) ? Number(SHEET_RAW) : SHEET_RAW;
const COLUMN = process.env.KET_XUAT_COL || 'B';
const NAME_COLUMN = process.env.KET_XUAT_NAME_COL || 'A';
const FORMATS = (process.env.KET_XUAT_FORMATS || 'word,pdf')
  .split(',')
  .map((f) => f.trim().toLowerCase())
  .filter(Boolean) as ExportFormat[];
const ALL_TABS = (process.env.KET_XUAT_ALL_TABS ?? '1') !== '0';
const START = Number(process.env.KET_XUAT_START || 1);
const LIMIT = Number(process.env.KET_XUAT_LIMIT || 0);
const OUT_ROOT = process.env.KET_XUAT_OUT || 'D:\\Anh_Test_Render';

/** Chờ sau khi mở màn chứng từ rồi mới bấm Ctrl+F3. */
const BEFORE_SHORTCUT_WAIT_MS = 3_000;
/** Thời gian tối đa chờ dữ liệu chứng từ tải xong (nút Mẫu in hết bị khóa). */
const VIEWER_WAIT_MS = Number(process.env.KET_XUAT_DATA_WAIT || 30) * 1000;
/** Thời gian tối đa cho mỗi chứng từ (nhiều tab x nhiều định dạng). */
const PER_ITEM_TIMEOUT_MS = 600_000;

interface Result {
  stt: number;
  row: number;
  code: string;
  excelName: string;
  name: string;
  status: 'OK' | 'MOT_PHAN' | 'KHONG_CO_DU_LIEU' | 'LOI';
  files: number;
  expected: number;
  folder: string;
  error: string;
}

test.use({ viewport: { width: 1920, height: 1080 }, acceptDownloads: true });

test('Kết xuất mẫu in ra Word và PDF theo danh sách Excel (Ctrl+F3)', async ({ page, loginPage, credentials }) => {
  const unknown = FORMATS.filter((f) => !(f in exportFormats));
  if (unknown.length) {
    throw new Error(`KET_XUAT_FORMATS không hợp lệ: ${unknown.join(', ')}. Dùng: ${Object.keys(exportFormats).join(', ')}`);
  }
  const all = await readColumn(EXCEL, SHEET, COLUMN, NAME_COLUMN);
  const items: ExcelValue[] = all.slice(START - 1, LIMIT > 0 ? START - 1 + LIMIT : undefined);
  test.skip(items.length === 0, `Không có dữ liệu ở cột ${COLUMN} sheet ${SHEET} file ${EXCEL}`);
  test.setTimeout(120_000 + items.length * PER_ITEM_TIMEOUT_MS);

  const runDir = path.join(OUT_ROOT, `Export_Run_${timestamp()}`);
  fs.mkdirSync(runDir, { recursive: true });
  console.log(`Đọc ${items.length} mã từ cột ${COLUMN} sheet ${SHEET}. Định dạng: ${FORMATS.join(', ')}. Lưu vào ${runDir}`);

  await test.step(`Đăng nhập đơn vị ${credentials.branch ?? '(mặc định)'}`, async () => {
    await loginPage.open();
    await loginPage.login(credentials);
    await loginPage.expectLoginSucceeded();
  });

  const main = new MainWindowPage(page);
  const preview = new PrintPreviewPage(page);
  await main.expectLoaded();

  const results: Result[] = [];
  for (const [index, item] of items.entries()) {
    const stt = START + index;
    const code = item.value.trim();
    const folder = path.join(runDir, `${String(stt).padStart(3, '0')}_${slug(code)}`);
    const result: Result = {
      stt, row: item.row, code, excelName: item.extra?.trim() ?? '', name: '', status: 'OK',
      files: 0, expected: 0, folder, error: '',
    };
    console.log(`[${stt}] Dòng ${item.row}: ${code}${result.excelName ? ` - ${result.excelName}` : ''}`);

    await test.step(`[${stt}] ${code}`, async () => {
      const errors: string[] = [];
      try {
        fs.mkdirSync(folder, { recursive: true });
        const opened = await main.openBySearch(code);
        result.name = opened.name;
        console.log(`  Đã mở ${opened.code} - ${opened.name}`);

        if (!(await main.waitViewerEnabled(VIEWER_WAIT_MS))) {
          result.status = 'KHONG_CO_DU_LIEU';
          result.error = `Sau ${VIEWER_WAIT_MS / 1000}s nút Mẫu in vẫn bị khóa (danh sách chứng từ trống hoặc tải quá lâu)`;
          await page.screenshot({ path: path.join(folder, '00_man_chung_tu.png') });
          console.log(`  Bỏ qua: ${result.error}`);
          return;
        }

        await preview.openWithShortcut('Control+F3', BEFORE_SHORTCUT_WAIT_MS);
        const exporter = new ExportPage(preview.previewPage);
        const tabCount = await preview.tabs.count();
        const tabIndexes = ALL_TABS && tabCount > 0 ? [...Array(tabCount).keys()] : [-1];
        result.expected = tabIndexes.length * FORMATS.length;

        for (const tabIndex of tabIndexes) {
          const tabName = tabIndex >= 0 ? await preview.selectTab(tabIndex) : 'mau_in';
          const baseName = `${String(Math.max(tabIndex, 0) + 1).padStart(2, '0')}_${slug(tabName)}`;
          for (const format of FORMATS) {
            try {
              const file = await exporter.exportTo(format, folder, baseName);
              result.files++;
              console.log(`  Kết xuất "${tabName}" ${format.toUpperCase()} -> ${file}`);
            } catch (error) {
              const message = `${tabName} ${format}: ${(error instanceof Error ? error.message : String(error)).split('\n')[0]}`;
              errors.push(message);
              console.log(`  LỖI kết xuất ${message}`);
              await preview.previewPage
                .screenshot({ path: path.join(folder, `loi_${baseName}_${format}.png`) })
                .catch(() => undefined);
            }
          }
        }
        await preview.goBack();
      } catch (error) {
        errors.push((error instanceof Error ? error.message : String(error)).split('\n')[0]);
        console.log(`  LỖI: ${errors.at(-1)}`);
        await page.screenshot({ path: path.join(folder, 'loi_man_hinh.png') }).catch(() => undefined);
        fs.writeFileSync(path.join(folder, 'loi.txt'), String(error instanceof Error ? error.stack : error), 'utf8');
        // Thoát mẫu in (nếu đang mở) để mục sau bắt đầu lại từ menu chính.
        await preview.goBack().catch(() => undefined);
        await page.keyboard.press('Escape').catch(() => undefined);
      } finally {
        if (result.status !== 'KHONG_CO_DU_LIEU' && errors.length > 0) {
          result.status = result.files > 0 ? 'MOT_PHAN' : 'LOI';
          result.error = errors.join(' | ');
        }
        results.push(result);
        writeCsv(path.join(runDir, 'ket_qua.csv'), results);
      }
    });
  }

  const count = (s: Result['status']) => results.filter((r) => r.status === s).length;
  const failed = results.filter((r) => r.status === 'LOI' || r.status === 'MOT_PHAN');
  const summary = `${count('OK')} OK, ${count('MOT_PHAN')} một phần, ${count('KHONG_CO_DU_LIEU')} không có dữ liệu, ${count('LOI')} lỗi`;
  console.log(`Xong: ${summary}. Kết quả: ${path.join(runDir, 'ket_qua.csv')}`);
  test.info().annotations.push({ type: 'ket_qua', description: summary });
  // Đánh dấu test lỗi (nhưng vẫn chạy hết danh sách) nếu có mục lỗi.
  if (failed.length > 0) {
    throw new Error(`${failed.length} chứng từ lỗi: ${failed.map((r) => `[${r.stt}] ${r.code}: ${r.error}`).join(' | ')}`);
  }
});

function writeCsv(file: string, rows: Result[]): void {
  const header = ['STT', 'Dong_Excel', 'Ma_chung_tu', 'Ten_Excel', 'Ten_chung_tu', 'Trang_thai', 'So_file', 'So_file_can', 'Thu_muc', 'Loi'];
  const escape = (v: unknown) => `"${String(v).replace(/"/g, '""')}"`;
  const lines = rows.map((r) =>
    [r.stt, r.row, r.code, r.excelName, r.name, r.status, r.files, r.expected, r.folder, r.error].map(escape).join(','),
  );
  // BOM để Excel đọc đúng tiếng Việt.
  fs.writeFileSync(file, '\uFEFF' + [header.join(','), ...lines].join('\r\n'), 'utf8');
}
