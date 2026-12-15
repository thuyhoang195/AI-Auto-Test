# Bravo10 WinApp automation (pywinauto)

## Cài đặt

```powershell
cd winapp
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

Điền vào `.env` ở thư mục gốc repo (xem `.env.example`):

```
BRAVO_WIN_EXE=D:\v10.9.8.0\Bravo10.exe
BRAVO_WIN_USERNAME=...
BRAVO_WIN_PASSWORD=...
```

## Chạy

```powershell
.venv\Scripts\python -X utf8 bravo_login.py              # đăng nhập
.venv\Scripts\python -X utf8 bravo_login.py --no-submit  # chỉ điền tên đăng nhập
.venv\Scripts\python -X utf8 inspect_login.py tree.txt   # in cây control để tìm selector

# Mở Phiếu thu (gõ PT ở ô tìm kiếm menu) -> F7 -> chụp từng tab mẫu in
.venv\Scripts\python -X utf8 print_preview_phieu_thu.py
.venv\Scripts\python -X utf8 print_preview_phieu_thu.py --pid 18388 --out D:\Anh_Test_Render
```

Ảnh lưu ở `<out>\PT_<yyyyMMdd_HHmmss>\NN_<ten_tab>.png`. Mặc định `--out D:\Anh_Test_Render`.
Nếu chưa có phiên Bravo đăng nhập, script tự gọi `bravo_login.login()`.
Khi mở nhiều phiên Bravo cùng lúc, dùng `--pid` để chọn phiên.

### Kết xuất mẫu in ra Word / PDF (Ctrl+F3 >> Báo cáo >> Kết xuất)

```powershell
.venv\Scripts\python -X utf8 ket_xuat_mau_in.py                         # mọi dòng cột A, Sheet3
.venv\Scripts\python -X utf8 ket_xuat_mau_in.py --start 1 --limit 1     # chạy thử 1 mã
.venv\Scripts\python -X utf8 ket_xuat_mau_in.py --formats pdf --no-all-tabs
.venv\Scripts\python -X utf8 ket_xuat_mau_in.py --explore               # dò giao diện, không kết xuất
```

File lưu ở `<out>\WinExport_Run_<yyyyMMdd_HHmmss>\<STT>_<mã>\NN_<tab>.docx|.pdf`, kèm `ket_qua.csv`.
Nếu không tìm thấy control trong hộp thoại Kết xuất, script ghi `cay_control_*.txt` vào thư mục của mã đó.

## Ghi chú

- `Bravo10.exe` là launcher: nó bung bản thật ra `%TEMP%\Bravo Software Company\...` rồi chạy
  tiến trình khác, nên script dò cửa sổ đăng nhập trên Desktop thay vì bám theo process vừa start.
  Nếu form đăng nhập đã mở sẵn thì script dùng luôn, không mở thêm.
- Form đăng nhập là WPF: ô tên `auto_id=txtUserName`, ô mật khẩu `auto_id=PART_PasswordBox`.
  Nút "Đăng nhập" là split button WPF, phần bấm chính không lộ ra dạng Button: script bấm vào
  nhãn `Text` "Đăng nhập" nằm trên nút. Mật khẩu được escape các ký tự `+ ^ % ~ ( ) { } [ ]`.
- Đăng nhập được coi là thành công khi xuất hiện cửa sổ `auto_id=MainWindow` có `menuStrip1`
  (tên UIA của cửa sổ chính chỉ là "Bravo 10", không có phần "» Màn hình cá nhân").
- Màn hình chính: nút menu là Button đầu tiên (không tên) trong `menuStrip1`. Khi bấm, focus vào ô
  tìm kiếm `textBox`. Gõ mã chứng từ chỉ lọc danh sách, cần `{DOWN}{ENTER}` để mở.
- Mỗi màn hình chứng từ là một cửa sổ top-level có `auto_id` = mã chứng từ (Phiếu thu: `PT`).
  F7 mở cửa sổ mẫu in `AccDocViewer_<mã>`. Các tab mẫu in là Button trong toolbar `tabStripSubLayout`.
- Ảnh được chụp bằng `PrintWindow`: chỉ chụp cửa sổ Bravo, không bị cửa sổ khác che.
- `pywinauto.timings.wait_until` chờ đến khi hàm trả về đúng `True`. Hàm nào trả về object (cửa sổ...)
  thì dùng `waiting.poll`.
