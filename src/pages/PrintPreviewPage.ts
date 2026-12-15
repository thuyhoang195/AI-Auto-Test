import path from 'node:path';
import { expect, type Locator, type Page } from '@playwright/test';
import { slug } from '../utils/text';
import { BasePage } from './BasePage';
import { mainWindowSelectors, printPreviewSelectors as s } from './main-window.selectors';

/** Giây chờ thêm sau khi mẫu in hiện ra để chữ ký, ảnh… vẽ xong rồi mới chụp. */
const RENDER_WAIT_MS = 2_000;

/**
 * Màn mẫu in (F7). Tùy loại chứng từ, BRAVO web mở mẫu in theo 2 kiểu:
 *  - ngay trong tab hiện tại (vd. Phiếu thu: #/reporter/view;id=AccDocViewer_PT)
 *  - ở một tab trình duyệt MỚI (vd. chứng từ nhân sự: #/reporter/view;id=HrmDocViewer_HAR)
 * `preview` là trang đang hiển thị mẫu in; `openedInNewTab` cho biết đang ở kiểu nào.
 */
export class PrintPreviewPage extends BasePage {
  private preview: Page;
  private openedInNewTab = false;

  constructor(page: Page) {
    super(page);
    this.preview = page;
  }

  get tabs(): Locator {
    return this.preview.locator(s.tab);
  }
  get moreTabs(): Locator {
    return this.preview.locator(s.moreTabs);
  }
  get report(): Locator {
    return this.preview.locator(s.report);
  }
  get backButton(): Locator {
    return this.preview.locator(s.backButton);
  }
  get loading(): Locator {
    return this.preview.getByText(s.loadingText);
  }

  /** Trang trình duyệt đang hiển thị mẫu in (tab hiện tại hoặc tab mới). */
  get previewPage(): Page {
    return this.preview;
  }

  /** Bấm vào lưới chứng từ, đợi `waitBeforeF7Ms` rồi bấm F7 và chờ màn mẫu in hiện ra (tab hiện tại hoặc tab mới). */
  async openWithF7(waitBeforeF7Ms = 3_000, timeout = 60_000): Promise<void> {
    await this.openWithShortcut('F7', waitBeforeF7Ms, timeout);
  }

  /**
   * Bấm vào lưới chứng từ, đợi `waitBeforeMs` rồi bấm phím tắt `key` (vd. "F7", "Control+F3")
   * và chờ màn mẫu in hiện ra. Phím tắt không mở được thì bấm nút "Mẫu in" trên thanh công cụ.
   */
  async openWithShortcut(key: string, waitBeforeMs = 3_000, timeout = 60_000): Promise<void> {
    // Bấm vào ô dữ liệu đầu tiên của lưới chứng từ để lưới có focus.
    const firstCell = this.page
      .locator('data-explorer .wj-flexgrid .wj-cells [role="gridcell"]:not(.wj-group)')
      .first();
    if (await firstCell.isVisible()) {
      await firstCell.click();
    }
    console.log(`  Chờ ${waitBeforeMs / 1000}s rồi bấm ${key}`);
    await this.page.waitForTimeout(waitBeforeMs);

    let opened = await this.pressAndWait(() => this.page.keyboard.press(key), 15_000);
    if (!opened) {
      console.log(`  ${key} không mở được mẫu in, bấm nút "Mẫu in" trên thanh công cụ`);
      opened = await this.pressAndWait(() => this.page.locator(mainWindowSelectors.viewerButton).first().click(), timeout);
    }
    if (!opened) {
      throw new Error(`Bấm ${key} và nút "Mẫu in" nhưng không mở được màn mẫu in (cả tab hiện tại lẫn tab mới)`);
    }
    if (this.openedInNewTab) {
      console.log('  Mẫu in mở ở tab trình duyệt mới');
    }
    await this.waitRendered(timeout);
  }

  /** Thực hiện `action` và chờ mẫu in hiện ra ở tab hiện tại hoặc ở tab mới. */
  private async pressAndWait(action: () => Promise<void>, timeout: number): Promise<boolean> {
    const context = this.page.context();
    const newTab = context.waitForEvent('page', { timeout }).catch(() => null);
    const sameTab = this.page
      .waitForURL(s.url, { timeout })
      .then(() => true)
      .catch(() => false);
    await action();
    const winner = await Promise.race([
      newTab.then((p) => (p ? { kind: 'new' as const, page: p } : null)),
      sameTab.then((ok) => (ok ? { kind: 'same' as const, page: this.page } : null)),
    ]);
    // Nếu nhánh thắng trả null (hết giờ), đợi nốt nhánh còn lại.
    const result =
      winner ??
      (await Promise.all([newTab, sameTab]).then(([p, ok]) =>
        p ? { kind: 'new' as const, page: p } : ok ? { kind: 'same' as const, page: this.page } : null,
      ));
    if (!result) return false;
    this.preview = result.page;
    this.openedInNewTab = result.kind === 'new';
    if (this.openedInNewTab) {
      await this.preview.waitForLoadState('domcontentloaded');
      await this.preview.setViewportSize(this.page.viewportSize() ?? { width: 1920, height: 1080 });
      await this.preview.bringToFront();
      await expect(this.preview).toHaveURL(s.url, { timeout });
    }
    return true;
  }

  async waitRendered(timeout = 60_000): Promise<void> {
    await expect(this.report).toBeVisible({ timeout });
    await expect(this.loading).toBeHidden({ timeout });
    await this.preview.waitForLoadState('networkidle', { timeout }).catch(() => undefined);
    await this.preview.waitForTimeout(RENDER_WAIT_MS);
  }

  /**
   * Bấm lần lượt từng tab mẫu in và chụp màn hình vào `outDir` (NN_<tên tab>.png).
   * Không có tab thì chụp 1 ảnh 01_mau_in.png. Trả về danh sách file đã lưu.
   */
  async captureAllTabs(outDir: string): Promise<string[]> {
    const files: string[] = [];
    const count = await this.tabs.count();
    if (count === 0) {
      const file = path.join(outDir, '01_mau_in.png');
      await this.preview.screenshot({ path: file });
      console.log(`  Đã chụp -> ${file}`);
      return [file];
    }
    if (await this.moreTabs.isVisible()) {
      console.warn('  Cảnh báo: có tab mẫu in bị ẩn trong nút ">>" vì không đủ chỗ, chỉ chụp các tab đang hiện.');
    }
    for (let i = 0; i < count; i++) {
      const name = await this.selectTab(i);
      const file = path.join(outDir, `${String(i + 1).padStart(2, '0')}_${slug(name)}.png`);
      await this.preview.screenshot({ path: file });
      console.log(`  Đã chụp tab "${name}" -> ${file}`);
      files.push(file);
    }
    return files;
  }

  /** Bấm tab mẫu in thứ `index` (từ 0), chờ vẽ xong. Trả về tên tab. */
  async selectTab(index: number): Promise<string> {
    const tab = this.tabs.nth(index);
    const name = (await tab.innerText()).trim() || (await tab.getAttribute('data-auto')) || `tab_${index + 1}`;
    await tab.click();
    await expect(tab).toHaveClass(/tab-active/);
    await this.waitRendered();
    return name;
  }

  /** Bấm "Quay lại" trên mẫu in rồi về lại màn chứng từ (đóng tab mẫu in nếu nó mở ở tab mới). */
  async goBack(timeout = 30_000): Promise<void> {
    if (!this.preview.isClosed() && (await this.backButton.isVisible().catch(() => false))) {
      await this.backButton.click();
      await this.preview.waitForTimeout(1_000);
    }
    if (this.openedInNewTab) {
      if (!this.preview.isClosed()) await this.preview.close();
      await this.page.bringToFront();
    } else if (s.url.test(this.page.url())) {
      // "Quay lại" chỉ đóng chế độ xem trước; trang mẫu in vẫn còn nên lùi lịch sử trình duyệt.
      await this.page.goBack({ waitUntil: 'domcontentloaded' });
    }
    this.preview = this.page;
    this.openedInNewTab = false;
    await expect(this.page).toHaveURL(mainWindowSelectors.mainWindowUrl, { timeout });
  }
}
