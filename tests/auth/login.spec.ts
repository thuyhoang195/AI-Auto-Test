import { expect, test } from '../../src/fixtures/test';

test.describe('Đăng nhập BRAVO', () => {
  test.beforeEach(async ({ loginPage }) => {
    await loginPage.open();
  });

  test('hiển thị form đăng nhập @smoke', async ({ loginPage }) => {
    await expect(loginPage.usernameInput).toBeVisible();
    await expect(loginPage.passwordInput).toBeVisible();
    await expect(loginPage.submitButton).toBeVisible();
  });

  test('chọn được kết nối @smoke', async ({ loginPage }) => {
    const connection = process.env.BRAVO_CONNECTION || 'PGE-Stable-B10R2';
    await loginPage.selectConnection(connection);
  });

  test('đăng nhập thành công với tài khoản hợp lệ @smoke', async ({ loginPage, credentials }) => {
    await loginPage.login(credentials);
    await loginPage.expectLoginSucceeded();
  });

  test('đăng nhập thất bại khi sai mật khẩu', async ({ page, loginPage, credentials }) => {
    // Chờ server phản hồi trước khi khẳng định vẫn ở trang đăng nhập.
    const serverResponse = page.waitForResponse((r) => r.request().method() === 'POST');
    // Sai mật khẩu thì không tới màn chọn đơn vị nên bỏ bước chọn đơn vị.
    await loginPage.login({ ...credentials, password: `${credentials.password}_sai`, branch: undefined });
    await serverResponse;
    await loginPage.expectStillOnLogin();
  });
});
