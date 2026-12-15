import path from 'node:path';
import dotenv from 'dotenv';

// Biến môi trường có sẵn (CI, terminal) được ưu tiên hơn giá trị trong .env.
dotenv.config({ path: path.resolve(__dirname, '../../.env'), quiet: true });

function required(name: string): string {
  const value = process.env[name];
  if (!value) {
    throw new Error(`Thiếu biến môi trường ${name}. Hãy khai báo trong file .env (xem .env.example).`);
  }
  return value;
}

export interface Credentials {
  username: string;
  password: string;
  connection: string;
  /** Mã đơn vị cơ sở chọn sau khi bấm Đăng nhập (vd. A01). Để trống nếu tài khoản chỉ có 1 đơn vị. */
  branch?: string;
}

export const env = {
  baseUrl: process.env.BASE_URL || 'https://b10-net8.bravo.com.vn',
  // Getter: chỉ báo lỗi thiếu tài khoản khi test thực sự cần đăng nhập.
  get credentials(): Credentials {
    return {
      username: required('BRAVO_USERNAME'),
      password: required('BRAVO_PASSWORD'),
      connection: required('BRAVO_CONNECTION'),
      branch: process.env.BRAVO_BRANCH?.trim() || undefined,
    };
  },
};
