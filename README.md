# BRAVO Playwright Automation (TypeScript)

Framework kiểm thử tự động chức năng đăng nhập BRAVO theo mô hình Page Object.

## Cài đặt

Yêu cầu Node.js 18 trở lên.

```powershell
npm install
```

```powershell
npx playwright install chromium
```

Tạo file `.env` từ `.env.example` rồi điền tài khoản. File `.env` đã được `.gitignore`.

## Chạy test

| Lệnh | Mục đích |
| --- | --- |
| `npm test` | Chạy toàn bộ test (headless) |
| `npm run test:headed` | Chạy có hiển thị trình duyệt |
| `npm run test:smoke` | Chỉ chạy test gắn `@smoke` |
| `npm run test:ui` | Playwright UI mode |
| `npm run test:debug` | Debug từng bước |
| `npm run report` | Mở báo cáo HTML |
| `npm run codegen` | Ghi thao tác để lấy selector |
| `npm run typecheck` | Kiểm tra kiểu TypeScript |

## Cấu trúc

```
playwright.config.ts          Cấu hình Playwright
src/config/env.ts             Đọc biến môi trường
src/pages/BasePage.ts         Lớp cơ sở cho page object
src/pages/LoginPage.ts        Thao tác và kiểm tra màn hình đăng nhập
src/pages/login.selectors.ts  Selector màn hình đăng nhập
src/fixtures/test.ts          Fixture dùng chung
tests/auth/login.spec.ts      Test case đăng nhập
```

## Test case

1. Hiển thị form đăng nhập (`@smoke`)
2. Chọn được kết nối (`@smoke`)
3. Đăng nhập thành công với tài khoản hợp lệ (`@smoke`)
4. Đăng nhập thất bại khi sai mật khẩu (lưu ý chính sách khoá tài khoản nếu chạy lặp nhiều lần)

## Lưu ý

- Nếu PowerShell báo `running scripts is disabled on this system`, dùng `npm.cmd` và `npx.cmd` thay cho `npm`, `npx`.
- Selector màn hình đăng nhập lấy từ giao diện thật (thuộc tính `data-auto`). Điều kiện "đăng nhập thành công"
  (URL chứa `main-window`) và request `POST` trong test sai mật khẩu chưa được kiểm chứng.
- Nếu Chromium của Playwright báo `spawn UNKNOWN` khi chạy có giao diện, đặt `PW_CHANNEL=chrome` trong `.env`.
- Trace, video trong `test-results/` và `playwright-report/` có thể chứa mật khẩu. Không chia sẻ công khai.

## Thêm màn hình mới

1. Tạo page object trong `src/pages/` kế thừa `BasePage`.
2. Khai báo fixture trong `src/fixtures/test.ts`.
3. Viết spec trong `tests/<module>/`.
