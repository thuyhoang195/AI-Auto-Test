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

  constructor(page: Page) {
    super(page);
    this.usernameInput = page.locator(loginSelectors.username);
    this.passwordInput = page.locator(loginSelectors.password);
    this.connectionButton = page.locator(loginSelectors.connectionButton);
    this.connectionMenu = page.locator(loginSelectors.connectionMenu);
    this.submitButton = page.locator(loginSelectors.submit);
    this.licenseExpiredNotice = page.getByText(loginSelectors.licenseExpiredText);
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

  async login({ username, password, connection }: Credentials): Promise<void> {
    // Chọn kết nối trước để việc đổi kết nối không làm mất dữ liệu đã nhập.
    await this.selectConnection(connection);
    await this.usernameInput.fill(username);
    await this.passwordInput.fill(password);
    await this.submitButton.click();
  }

  async expectLoginSucceeded(): Promise<void> {
    await expect(this.page).not.toHaveURL(/auth\/login/, { timeout: 45_000 });
    await expect(this.page).toHaveURL(/main-window/);
    await expect(this.passwordInput).toBeHidden();
  }

  async expectStillOnLogin(): Promise<void> {
    await expect(this.page).toHaveURL(/auth\/login/);
    await expect(this.passwordInput).toBeVisible();
  }
}
