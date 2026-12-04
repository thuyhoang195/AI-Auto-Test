import { defineConfig, devices } from '@playwright/test';
import { env } from './src/config/env';

export default defineConfig({
  testDir: './tests',
  timeout: 90_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  // Chạy tuần tự để không đăng nhập đồng thời bằng cùng một tài khoản.
  workers: 1,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: env.baseUrl,
    viewport: { width: 1440, height: 900 },
    locale: 'vi-VN',
    actionTimeout: 15_000,
    navigationTimeout: 45_000,
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
    // Lưu ý: trace ghi lại cả giá trị đã nhập (kể cả mật khẩu). Không chia sẻ công khai.
    trace: 'retain-on-failure',
  },
  projects: [
    {
      name: 'chromium',
      use: {
        ...devices['Desktop Chrome'],
        viewport: { width: 1440, height: 900 },
        // PW_CHANNEL=chrome | msedge: dùng trình duyệt cài sẵn trên máy thay cho Chromium của Playwright.
        channel: process.env.PW_CHANNEL || undefined,
      },
    },
  ],
});
