/**
 * Toàn bộ selector của màn hình đăng nhập, lấy từ giao diện thật (BRAVO 10, phiên bản 10.9.7.0).
 * Ưu tiên thuộc tính `data-auto` mà ứng dụng cung cấp sẵn cho automation.
 */
export const loginSelectors = {
  username: '[data-auto="txtUserName"] input',
  // Ô mật khẩu của BRAVO có type="text" khi mới tải trang nên không dùng input[type=password].
  password: '[data-auto="txtPassword"] input',
  submit: '[data-auto="btnLogin"] > button',
  connectionButton: '[data-auto="btnSettings"] > button',
  connectionMenu: '.login-connection-menu',

  licenseExpiredText: /hết hạn được cấp phép truy cập/i,
};
