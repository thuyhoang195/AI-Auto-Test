/**
 * Toàn bộ selector của màn hình đăng nhập.
 *
 * CHƯA KIỂM CHỨNG trên giao diện thật: tại thời điểm tạo framework, server trả về
 * trang "hết hạn được cấp phép truy cập" thay cho form đăng nhập.
 * Khi trang hoạt động lại, chạy `npm run codegen` để lấy selector chính xác và sửa tại đây.
 */
export const loginSelectors = {
  username: [
    'input[formcontrolname*="user" i]',
    'input[name*="user" i]',
    'input[id*="user" i]',
    'input[autocomplete="username"]',
    'input[placeholder*="đăng nhập" i]',
    'input[placeholder*="người dùng" i]',
    'input[placeholder*="user" i]',
  ].join(', '),

  password: 'input[type="password"]',

  connection: [
    'select',
    '[formcontrolname*="connect" i] input',
    'input[formcontrolname*="connect" i]',
    '[formcontrolname*="connect" i][role="combobox"]',
    'input[name*="connect" i]',
    'input[id*="connect" i]',
    'input[placeholder*="kết nối" i]',
    'input[placeholder*="connection" i]',
    '[role="combobox"]',
  ].join(', '),

  submitName: /đăng nhập|log ?in|sign ?in/i,

  licenseExpiredText: /hết hạn được cấp phép truy cập/i,
};
