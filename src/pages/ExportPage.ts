import path from 'node:path';
import { expect, type Locator, type Page } from '@playwright/test';
import { BasePage } from './BasePage';
import { exportSelectors as s } from './main-window.selectors';

/** Định dạng kết xuất hỗ trợ: chữ để tìm ô định dạng trên màn Kết xuất và đuôi file mặc định. */
export const exportFormats = {
  word: { label: 'Microsoft Word', ext: '.docx' },
  pdf: { label: 'PDF', ext: '.pdf' },
} as const;
export type ExportFormat = keyof typeof exportFormats;

/**
 * Màn "Kết xuất" mở từ menu Báo cáo >> 7. Kết xuất... trên màn mẫu in.
 * `page` là trang trình duyệt đang hiển thị mẫu in (có thể là tab mới mở bằng Ctrl+F3).
 */
export class ExportPage extends BasePage {
  readonly reportMenu: Locator;
  readonly exportItem: Locator;
  readonly formatOptions: Locator;
  readonly executeButton: Locator;
  readonly exitButton: Locator;
  readonly doneText: Locator;

  constructor(page: Page) {
    super(page);
    this.reportMenu = page.locator(s.menu).filter({ hasText: s.menuText }).filter({ visible: true }).first();
    this.exportItem = page.locator(s.exportItem).filter({ visible: true }).first();
    this.formatOptions = page.locator(s.formatOption);
    this.executeButton = page.locator(s.executeButton).filter({ visible: true }).first();
    this.exitButton = page.locator(s.exitButton).filter({ visible: true }).first();
    this.doneText = page.getByText(s.doneText);
  }

  /** Báo cáo >> 7. Kết xuất... và chờ màn Kết xuất hiện ra. */
  async open(): Promise<void> {
    await this.reportMenu.click();
    await expect(this.exportItem, 'Menu Báo cáo không có mục "Kết xuất"').toBeVisible();
    await this.exportItem.click();
    await expect(this.executeButton, 'Không mở được màn Kết xuất').toBeVisible({ timeout: 30_000 });
  }

  /** Chọn ô định dạng file và kiểm tra ô đã được đánh dấu. */
  async selectFormat(format: ExportFormat): Promise<void> {
    const option = this.formatOptions.filter({ hasText: exportFormats[format].label }).first();
    await option.click();
    await expect(option, `Chưa chọn được định dạng ${exportFormats[format].label}`).toHaveClass(s.formatSelectedClass);
  }

  /**
   * Bấm "Bắt đầu thực hiện", chờ file tải về và lưu vào `outDir/<baseName><đuôi file>`.
   * Trả về đường dẫn file đã lưu.
   */
  async execute(format: ExportFormat, outDir: string, baseName: string, timeout = 120_000): Promise<string> {
    const download = this.page.waitForEvent('download', { timeout });
    await this.executeButton.click();
    const file = await download;
    const failure = await file.failure();
    if (failure) {
      throw new Error(`Tải file kết xuất ${format} lỗi: ${failure}`);
    }
    const ext = path.extname(file.suggestedFilename()) || exportFormats[format].ext;
    const target = path.join(outDir, `${baseName}${ext}`);
    await file.saveAs(target);
    await expect(this.doneText, 'Màn Kết xuất không báo "Đã thực hiện xong"').toBeVisible({ timeout });
    return target;
  }

  /** Bấm "Thoát ra" để về lại màn mẫu in. */
  async exit(): Promise<void> {
    await this.exitButton.click();
    await expect(this.reportMenu, 'Chưa quay lại màn mẫu in sau khi thoát Kết xuất').toBeVisible({ timeout: 30_000 });
  }

  /** Mở màn Kết xuất, chọn định dạng, thực hiện, lưu file rồi thoát ra. */
  async exportTo(format: ExportFormat, outDir: string, baseName: string): Promise<string> {
    await this.open();
    try {
      await this.selectFormat(format);
      return await this.execute(format, outDir, baseName);
    } finally {
      // Luôn thoát màn Kết xuất (kể cả khi lỗi) để lần kết xuất sau bắt đầu từ màn mẫu in.
      await this.exit().catch(() => undefined);
    }
  }
}
