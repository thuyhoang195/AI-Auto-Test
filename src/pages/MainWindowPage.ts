import { expect, type Locator, type Page } from '@playwright/test';
import { sameText } from '../utils/text';
import { BasePage } from './BasePage';
import { mainWindowSelectors as s } from './main-window.selectors';

export class MainWindowPage extends BasePage {
  readonly startMenuButton: Locator;
  readonly quickSearchInput: Locator;
  readonly searchResults: Locator;
  readonly viewerButton: Locator;

  constructor(page: Page) {
    super(page);
    this.startMenuButton = page.locator(s.startMenuButton);
    this.quickSearchInput = page.locator(s.quickSearch);
    this.searchResults = page.locator(s.startMenuDropdown).locator(s.searchResult);
    this.viewerButton = page.locator(s.viewerButton).first();
  }

  async expectLoaded(): Promise<void> {
    await expect(this.page).toHaveURL(s.mainWindowUrl, { timeout: 45_000 });
    await expect(this.startMenuButton).toBeVisible({ timeout: 45_000 });
  }

  /**
   * Mở menu chính, gõ `search` vào ô "Gõ vào giá trị cần tìm" và mở kết quả khớp.
   * Kết quả được chọn khi tên (text) hoặc mã (data-auto) trùng `search`; nếu chỉ có 1 kết quả thì lấy luôn.
   * Trả về mã chứng từ (data-auto) và tên của kết quả đã mở.
   */
  async openBySearch(search: string): Promise<{ code: string; name: string }> {
    if (!(await this.quickSearchInput.isVisible())) {
      await this.startMenuButton.click();
    }
    await expect(this.quickSearchInput).toBeVisible();
    // pressSequentially giữ nguyên từng ký tự (kể cả khoảng trắng) như trong Excel.
    await this.quickSearchInput.fill('');
    await this.quickSearchInput.pressSequentially(search, { delay: 30 });
    await expect(this.searchResults.first(), `Không có kết quả tìm cho "${search}"`).toBeVisible();
    // Chờ danh sách lọc xong.
    await this.page.waitForTimeout(800);

    const candidates = await this.searchResults.evaluateAll((els) =>
      els
        .filter((e) => (e as HTMLElement).offsetParent !== null)
        .map((e) => ({ code: e.getAttribute('data-auto') ?? '', name: (e as HTMLElement).innerText.trim() })),
    );
    const match =
      candidates.find((c) => sameText(c.name, search)) ??
      candidates.find((c) => sameText(c.code, search)) ??
      (candidates.length === 1 ? candidates[0] : undefined);
    if (!match) {
      throw new Error(
        `Không có kết quả trùng "${search}". Các kết quả: ${candidates.map((c) => `${c.code} | ${c.name}`).join('; ')}`,
      );
    }

    const before = this.page.url();
    await this.searchResults.and(this.page.locator(`[data-auto="${match.code}"]`)).filter({ visible: true }).first().click();
    await expect(this.page, `Không mở được "${match.name}"`).not.toHaveURL(before, { timeout: 60_000 });
    // Một số màn (vd. nhân sự) có tiêu đề khác tên menu nên chỉ chờ trang tải xong.
    await this.page.waitForLoadState('networkidle', { timeout: 30_000 }).catch(() => undefined);
    // Chờ màn chứng từ hiện ra hẳn.
    await expect(this.page.locator(`data-explorer[data-auto="${match.code}"]`).first()).toBeVisible({ timeout: 60_000 });
    return match;
  }

  /**
   * Chờ dữ liệu chứng từ tải xong: nút "Mẫu in" hết bị khóa. Trả về false nếu sau `timeout` vẫn khóa
   * (danh sách thật sự trống).
   */
  async waitViewerEnabled(timeout = 30_000): Promise<boolean> {
    const deadline = Date.now() + timeout;
    while (Date.now() < deadline) {
      if ((await this.viewerButton.isVisible()) && !(await this.isViewerDisabled())) return true;
      await this.page.waitForTimeout(500);
    }
    return false;
  }

  async isViewerDisabled(): Promise<boolean> {
    if (!(await this.viewerButton.isVisible())) return false;
    return ((await this.viewerButton.getAttribute('class')) ?? '').includes('wj-state-disabled');
  }
}
