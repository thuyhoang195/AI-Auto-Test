import { expect, type Locator, type Page } from '@playwright/test';
import type { Credentials } from '../config/env';
import { BasePage } from './BasePage';
import { loginSelectors } from './login.selectors';

export class LoginPage extends BasePage {
  static readonly path = '/#/auth/login?returnUrl=main-window';

  readonly usernameInput: Locator;
  readonly passwordInput: Locator;
  readonly connectionButton: Locator;
  readonly connectionMenu: Locator;
  readonly submitButton: Locator;
  readonly licenseExpiredNotice: Locator;
  readonly branchLink: Locator;
  readonly branchSearchInput: Locator;
  readonly branchItems: Locator;
  readonly selectedBranch: Locator;
  readonly branchSubmitButton: Locator;

  constructor(page: Page) {
    super(page);
    this.usernameInput = page.locator(loginSelectors.username);
    this.passwordInput = page.locator(loginSelectors.password);
    this.connectionButton = page.locator(loginSelectors.connectionButton);
    this.connectionMenu = page.locator(loginSelectors.connectionMenu);
    this.submitButton = page.locator(loginSelectors.submit);
    this.licenseExpiredNotice = page.getByText(loginSelectors.licenseExpiredText);
    this.branchLink = page.locator(loginSelectors.branchLink);
    this.branchSearchInput = page.locator(loginSelectors.branchSearch);
    this.branchItems = page.locator(loginSelectors.branchItem);
    this.selectedBranch = page.locator(loginSelectors.branchItemSelected);
    this.branchSubmitButton = page.locator(loginSelectors.branchSubmit);
  }

  /** Mở trang đăng nhập, báo lỗi rõ ràng nếu dịch vụ đã hết hạn cấp phép. */
  async open(): Promise<void> {
    await this.goto(LoginPage.path);
    await expect(this.passwordInput.or(this.licenseExpiredNotice).first()).toBeVisible({ timeout: 30_000 });
    if (await this.licenseExpiredNotice.isVisible()) {
      throw new Error(
        'Server BRAVO trả về thông báo "hết hạn được cấp phép truy cập" nên không có form đăng nhập. ' +
          'Liên hệ CSKH/CBNV triển khai BRAVO để gia hạn.',
      );
    }
  }

  /** Chọn kết nối trong menu của nút "Kết nối: ...". */
  async selectConnection(connection: string): Promise<void> {
    await this.connectionButton.click();
    await this.connectionMenu.locator(`[data-auto="${connection}"]`).click();
    await this.expectConnection(connection);
  }

  async expectConnection(connection: string): Promise<void> {
    await expect(this.connectionButton).toHaveText(`Kết nối: ${connection}`);
  }

  async login({ username, password, connection, branch }: Credentials): Promise<void> {
    // Chọn kết nối trước để việc đổi kết nối không làm mất dữ liệu đã nhập.
    await this.selectConnection(connection);
    await this.usernameInput.fill(username);
    await this.passwordInput.fill(password);
    if (branch) {
      // Bấm link "Chọn đơn vị cơ sở" thay cho nút Đăng nhập, chọn đơn vị rồi mới đăng nhập.
      await this.branchLink.click();
      await this.page.waitForURL(loginSelectors.branchPageUrl, { timeout: 45_000 });
      await this.selectBranch(branch);
    } else {
      await this.submitButton.click();
    }
  }

  /** Chọn đơn vị cơ sở theo mã (phần trước dấu ":" của dòng, vd. "A01: Văn phòng ...") và đăng nhập. */
  async selectBranch(branch: string): Promise<void> {
    const code = branch.trim();
    // Lọc danh sách để dòng cần chọn chắc chắn hiển thị (lưới ảo chỉ vẽ các dòng trong khung nhìn).
    await this.branchSearchInput.fill(code);
    const item = this.branchItems.filter({ hasText: new RegExp(`^\\s*${escapeRegExp(code)}\\s*:`) });
    await expect(item, `Không thấy đơn vị cơ sở "${code}" trong danh sách`).toHaveCount(1);
    await item.click();
    await expect(this.selectedBranch).toContainText(`${code}:`);
    await this.branchSubmitButton.click();
  }

  async expectLoginSucceeded(): Promise<void> {
    await expect(this.page).not.toHaveURL(/auth\/(login|select-branch)/, { timeout: 45_000 });
    await expect(this.page).toHaveURL(/main-window/);
    await expect(this.passwordInput).toBeHidden();
  }

  async expectStillOnLogin(): Promise<void> {
    await expect(this.page).toHaveURL(/auth\/login/);
    await expect(this.passwordInput).toBeVisible();
  }
}

function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}
