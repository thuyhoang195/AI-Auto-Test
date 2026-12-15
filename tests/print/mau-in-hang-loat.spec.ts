import fs from 'node:fs';
import path from 'node:path';
import { test } from '../../src/fixtures/test';
import { MainWindowPage } from '../../src/pages/MainWindowPage';
import { PrintPreviewPage } from '../../src/pages/PrintPreviewPage';
import { readColumn, type ExcelValue } from '../../src/utils/excel';
import { slug, timestamp } from '../../src/utils/text';

/**
 * Mở hàng loạt chứng từ trên BRAVO web, bấm F7 và chụp tất cả tab mẫu in.
 * Giá trị tìm chứng từ lấy từ cột A (tên chứng từ) Sheet3 file Excel.
 *
 * Tùy chỉnh bằng biến môi trường (hoặc .env):
 *   MAU_IN_EXCEL  đường dẫn file Excel      (mặc định D:\Anh_Test_Render\Groupincolumn.xlsx)
 *   MAU_IN_SHEET  số thứ tự hoặc tên sheet  (mặc định 3)
 *   MAU_IN_COL    cột lấy giá trị tìm       (mặc định A)
 *   MAU_IN_NAME_COL cột đặt tên thư mục ảnh ###_<giá trị> (mặc định B)
 *   MAU_IN_START  bắt đầu từ mục thứ mấy     (mặc định 1)
 *   MAU_IN_LIMIT  số mục chạy (0 = tất cả)   (mặc định 0)
 *   MAU_IN_OUT    thư mục lưu ảnh           (mặc định D:\Anh_Test_Render)
 */
const EXCEL = process.env.MAU_IN_EXCEL || 'D:\\Anh_Test_Render\\Groupincolumn.xlsx';
const SHEET = /^\d+$/.test(process.env.MAU_IN_SHEET || '3') ? Number(process.env.MAU_IN_SHEET || 3) : process.env.MAU_IN_SHEET!;
const COLUMN = process.env.MAU_IN_COL || 'A';
const NAME_COLUMN = process.env.MAU_IN_NAME_COL || 'B';
const START = Number(process.env.MAU_IN_START || 1);
const LIMIT = Number(process.env.MAU_IN_LIMIT || 0);
const OUT_ROOT = process.env.MAU_IN_OUT || 'D:\\Anh_Test_Render';

/** Chờ sau khi mở màn chứng từ rồi mới bấm F7. */
const BEFORE_F7_WAIT_MS = 3_000;
/** Thời gian tối đa chờ dữ liệu chứng từ tải xong (nút Mẫu in hết bị khóa). */
const VIEWER_WAIT_MS = Number(process.env.MAU_IN_DATA_WAIT || 30) * 1000;
/** Thời gian tối đa cho mỗi chứng từ. */
const PER_ITEM_TIMEOUT_MS = 180_000;

interface Result {
  stt: number;
  row: number;
  search: string;
  code: string;
  name: string;
  status: 'OK' | 'KHONG_CO_DU_LIEU' | 'LOI';
  images: number;
  folder: string;
  error: string;
}

test.use({ viewport: { width: 1920, height: 1080 } });

test('Chụp mẫu in hàng loạt theo danh sách Excel', async ({ page, loginPage, credentials }) => {
  const all = await readColumn(EXCEL, SHEET, COLUMN, NAME_COLUMN);
  const items: ExcelValue[] = all.slice(START - 1, LIMIT > 0 ? START - 1 + LIMIT : undefined);
  test.skip(items.length === 0, `Không có dữ liệu ở cột ${COLUMN} sheet ${SHEET} file ${EXCEL}`);
  test.setTimeout(120_000 + items.length * PER_ITEM_TIMEOUT_MS);

  const runDir = path.join(OUT_ROOT, `Web_Run_${timestamp()}`);
  fs.mkdirSync(runDir, { recursive: true });
  console.log(`Đọc ${items.length} giá trị từ cột ${COLUMN} sheet ${SHEET}. Lưu ảnh vào ${runDir}`);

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
    // Thư mục ảnh: ###_<giá trị cột B>; cột B trống thì dùng giá trị cột A.
    const folderName = item.extra?.trim() ? item.extra : item.value;
    const folder = path.join(runDir, `${String(stt).padStart(3, '0')}_${slug(folderName)}`);
    const result: Result = {
      stt, row: item.row, search: item.value, code: '', name: '', status: 'OK', images: 0, folder, error: '',
    };
    console.log(`[${stt}] Dòng ${item.row}: "${item.value}"`);

    await test.step(`[${stt}] ${item.value}`, async () => {
      try {
        fs.mkdirSync(folder, { recursive: true });
        const opened = await main.openBySearch(item.value);
        result.code = opened.code;
        result.name = opened.name;
        console.log(`  Đã mở ${opened.code} - ${opened.name}`);

        // Chờ dữ liệu tải xong (nút Mẫu in hết bị khóa); quá thời gian mới coi là không có dữ liệu.
        if (!(await main.waitViewerEnabled(VIEWER_WAIT_MS))) {
          result.status = 'KHONG_CO_DU_LIEU';
          result.error = `Sau ${VIEWER_WAIT_MS / 1000}s nút Mẫu in vẫn bị khóa (danh sách chứng từ trống hoặc tải quá lâu)`;
          await page.screenshot({ path: path.join(folder, '00_man_chung_tu.png') });
          console.log(`  Bỏ qua: ${result.error}`);
          return;
        }

        await preview.openWithF7(BEFORE_F7_WAIT_MS);
        const files = await preview.captureAllTabs(folder);
        result.images = files.length;
        await preview.goBack();
      } catch (error) {
        result.status = 'LOI';
        result.error = (error instanceof Error ? error.message : String(error)).split('\n')[0];
        console.log(`  LỖI: ${result.error}`);
        await page.screenshot({ path: path.join(folder, 'loi_man_hinh.png') }).catch(() => undefined);
        fs.writeFileSync(path.join(folder, 'loi.txt'), String(error instanceof Error ? error.stack : error), 'utf8');
        // Thoát mẫu in (nếu đang mở) để mục sau bắt đầu lại từ menu chính.
        await preview.goBack().catch(() => undefined);
        await page.keyboard.press('Escape').catch(() => undefined);
      } finally {
        results.push(result);
        writeCsv(path.join(runDir, 'ket_qua.csv'), results);
      }
    });
  }

  const ok = results.filter((r) => r.status === 'OK').length;
  const noData = results.filter((r) => r.status === 'KHONG_CO_DU_LIEU').length;
  const failed = results.filter((r) => r.status === 'LOI');
  console.log(`Xong: ${ok} OK, ${noData} không có dữ liệu, ${failed.length} lỗi. Kết quả: ${path.join(runDir, 'ket_qua.csv')}`);
  test.info().annotations.push({ type: 'ket_qua', description: `${ok} OK, ${noData} không có dữ liệu, ${failed.length} lỗi` });
  // Đánh dấu test lỗi (nhưng vẫn chạy hết danh sách) nếu có mục lỗi.
  if (failed.length > 0) {
    throw new Error(`${failed.length} chứng từ lỗi: ${failed.map((r) => `[${r.stt}] ${r.search.trim()}: ${r.error}`).join(' | ')}`);
  }
});

function writeCsv(file: string, rows: Result[]): void {
  const header = ['STT', 'Dong_Excel', 'Gia_tri_tim', 'Ma_chung_tu', 'Ten_chung_tu', 'Trang_thai', 'So_anh', 'Thu_muc', 'Loi'];
  const escape = (v: unknown) => `"${String(v).replace(/"/g, '""')}"`;
  const lines = rows.map((r) =>
    [r.stt, r.row, r.search, r.code, r.name, r.status, r.images, r.folder, r.error].map(escape).join(','),
  );
  // BOM để Excel đọc đúng tiếng Việt.
  fs.writeFileSync(file, '\uFEFF' + [header.join(','), ...lines].join('\r\n'), 'utf8');
}
