import { expect, type Locator, type Page } from '@playwright/test';
import type { Credentials } from '../config/env';
import { BasePage } from './BasePage';
import { loginSelectors } from './login.selectors';

export class LoginPage extends BasePage {
  static readonly path = '/#/auth/login?returnUrl=main-window';

  readonly usernameInput: Locator;
  readonly passwordInput: Locator;
  readonly connectionField: Locator;
  readonly submitButton: Locator;
  readonly licenseExpiredNotice: Locator;

  constructor(page: Page) {
    super(page);
    this.usernameInput = page.locator(loginSelectors.username).first();
    this.passwordInput = page.locator(loginSelectors.password).first();
    this.connectionField = page.locator(loginSelectors.connection).first();
    this.submitButton = page.getByRole('button', { name: loginSelectors.submitName }).first();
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

  /** Chọn kết nối. Hỗ trợ <select>, combobox/dropdown tuỳ biến và ô nhập tự do. */
  async selectConnection(connection: string): Promise<void> {
    const field = this.connectionField;
    await expect(field).toBeVisible();

    if (await field.evaluate((el) => el.tagName === 'SELECT')) {
      await field.selectOption({ label: connection });
      return;
    }

    if ((await this.readValue(field)) === connection) return;

    await field.click();
    if (await field.isEditable()) {
      await field.fill(connection);
    }

    const option = this.page
      .getByRole('option', { name: connection, exact: true })
      .or(this.page.getByText(connection, { exact: true }))
      .first();
    const hasOption = await option
      .waitFor({ state: 'visible', timeout: 5_000 })
      .then(() => true)
      .catch(() => false);

    if (hasOption) {
      await option.click();
    } else {
      await field.press('Tab');
    }

    await expect
      .poll(() => this.readValue(field), { message: `Không chọn được kết nối "${connection}"` })
      .toContain(connection);
  }

  async login({ username, password, connection }: Credentials): Promise<void> {
    await this.usernameInput.fill(username);
    await this.passwordInput.fill(password);
    await this.selectConnection(connection);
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

  private async readValue(field: Locator): Promise<string> {
    return field.evaluate((el) =>
      (el instanceof HTMLInputElement ? el.value : (el.textContent ?? '')).trim(),
    );
  }
}
