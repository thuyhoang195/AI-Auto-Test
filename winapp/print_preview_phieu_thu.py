"""Mở màn hình Phiếu thu, bấm F7 (xem trước khi in) rồi chụp ảnh từng tab mẫu in.

Luồng:
    1. Dùng phiên Bravo10 đã đăng nhập (nếu chưa có thì chạy bravo_login.login()).
    2. Bấm nút menu (ô lưới góc trái), gõ mã "PT" vào ô "Gõ vào giá trị cần tìm", Enter.
    3. Ở màn hình Phiếu thu, bấm F7 để mở "Mẫu in ... - Xem trước khi in".
    4. Lần lượt bấm từng tab mẫu in ở đáy cửa sổ và chụp riêng cửa sổ Bravo.

Cách dùng:
    .venv\\Scripts\\python -X utf8 print_preview_phieu_thu.py [--code PT] [--out D:\\Anh_Test_Render]
"""
from __future__ import annotations

import argparse
import ctypes
import re
import time
from datetime import datetime
from pathlib import Path

import win32con
import win32gui
import win32ui
from PIL import Image
from pywinauto import Application, Desktop
from pywinauto.keyboard import send_keys
from pywinauto.timings import wait_until
from waiting import poll
from pywinauto.uia_defines import IUIA
from pywinauto.uia_element_info import UIAElementInfo

from bravo_login import escape_keys, login

OPEN_TIMEOUT = 60      # giây chờ mở màn hình chứng từ / xem trước
RENDER_WAIT = 3.0      # giây chờ tối thiểu sau khi đổi tab mẫu in
BEFORE_F7_WAIT = 3.0   # giây chờ sau khi mở màn hình chứng từ rồi mới bấm F7
RENDER_TIMEOUT = 30    # giây chờ tối đa thanh trạng thái báo "Đã tạo xong báo cáo"

ctypes.windll.user32.SetProcessDPIAware()


# ---------------------------------------------------------------- tiện ích ---
def bravo_windows(pid: int | None = None):
    kw = {"process": pid} if pid else {}
    return Desktop(backend="uia").windows(visible_only=True, **kw)


def find_main_window(pid: int | None = None):
    """Cửa sổ chính Bravo đã đăng nhập (auto_id=MainWindow, có menuStrip1)."""
    desk = Desktop(backend="uia")
    for w in bravo_windows(pid):
        if w.element_info.automation_id == "MainWindow" and w.window_text().startswith("Bravo 10"):
            spec = desk.window(handle=w.handle)
            if spec.child_window(auto_id="menuStrip1").exists(timeout=0):
                return spec
    return None


def wait_top_window(pid: int, predicate, timeout=OPEN_TIMEOUT, what="cửa sổ"):
    desk = Desktop(backend="uia")

    def probe():
        for w in bravo_windows(pid):
            if predicate(w):
                return desk.window(handle=w.handle)
        return None

    return poll(timeout, 0.5, probe, what)  # hết giờ -> TimeoutError


def capture_window(hwnd: int, out: Path):
    """Chụp riêng một cửa sổ bằng PrintWindow: không bị cửa sổ khác che."""
    l, t, r, b = win32gui.GetWindowRect(hwnd)
    w, h = r - l, b - t
    hwnd_dc = win32gui.GetWindowDC(hwnd)
    src = win32ui.CreateDCFromHandle(hwnd_dc)
    mem = src.CreateCompatibleDC()
    bmp = win32ui.CreateBitmap()
    bmp.CreateCompatibleBitmap(src, w, h)
    mem.SelectObject(bmp)
    ctypes.windll.user32.PrintWindow(hwnd, mem.GetSafeHdc(), 2)  # PW_RENDERFULLCONTENT
    info = bmp.GetInfo()
    img = Image.frombuffer("RGB", (info["bmWidth"], info["bmHeight"]),
                           bmp.GetBitmapBits(True), "raw", "BGRX", 0, 1)
    img.save(out)
    win32gui.DeleteObject(bmp.GetHandle())
    mem.DeleteDC()
    src.DeleteDC()
    win32gui.ReleaseDC(hwnd, hwnd_dc)


def slug(text: str) -> str:
    table = str.maketrans("đĐ", "dD")
    import unicodedata
    s = unicodedata.normalize("NFD", text.translate(table))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")


# --------------------------------------------------------------- các bước ---
def open_voucher_by_code(main, code: str, name: str | None = None, timeout=OPEN_TIMEOUT,
                         voucher_code: str | None = None):
    """Bấm nút menu, gõ `code` (mã hoặc tên chứng từ) vào ô tìm kiếm rồi Enter.
    Trả về cửa sổ chứng từ.

    Nhận cửa sổ khi auto_id = `code` hoặc `voucher_code` (mã, vd "PT"), hoặc tiêu đề
    = `code` / bắt đầu bằng `code` + " " (vd "Bút toán điều chỉnh sau khóa sổ"),
    hoặc tiêu đề = `name`.
    """
    pid = main.wrapper_object().element_info.process_id

    main.set_focus()
    menu_btn = main.child_window(auto_id="menuStrip1").children(control_type="Button")[0]
    menu_btn.click_input()

    # Ô "Gõ vào giá trị cần tìm" (auto_id=textBox) nhận focus ngay khi popup mở.
    def search_box_focused():
        f = UIAElementInfo(IUIA().iuia.GetFocusedElement())
        return f.automation_id == "textBox" and f.process_id == pid

    wait_until(10, 0.3, search_box_focused)
    # Gõ nguyên văn: giữ khoảng trắng (mặc định send_keys bỏ phím cách) và ký tự đặc biệt.
    send_keys(escape_keys(code), with_spaces=True, with_tabs=True, pause=0.05)
    time.sleep(1.0)            # chờ danh sách lọc theo mã
    # Danh sách lọc ra kết quả nhưng chưa chọn dòng nào: xuống dòng đầu rồi Enter.
    send_keys("{DOWN}{ENTER}")
    print(f"Đã gõ '{code}' vào ô tìm kiếm menu, chọn kết quả đầu tiên")

    # Cửa sổ chứng từ có auto_id = mã chứng từ (Phiếu thu: "PT").
    # Nếu màn hình đã mở sẵn, Bravo chỉ kích hoạt lại nó: chấp nhận cả trường hợp đó.
    def is_voucher(w):
        if w.element_info.automation_id in ("MainWindow", "") or w.element_info.automation_id.startswith("AccDocViewer"):
            return False
        title = w.window_text().strip()
        auto_id = w.element_info.automation_id
        typed = code.strip()
        return (auto_id == typed                                       # gõ mã, vd "PT"
                or bool(voucher_code and auto_id == voucher_code.strip())  # mã đi kèm tên
                or title == typed                                      # gõ tên, vd "Phiếu chi tiền mặt"
                or title.startswith(typed + " ")                       # tên đầy đủ dài hơn tên gõ
                or bool(name and title == name.strip()))

    win = wait_top_window(pid, is_voucher, timeout=timeout, what=f"màn hình chứng từ {code}")
    print(f"Đã mở: {win.window_text()}")
    return win


def open_print_preview(voucher_win, timeout=OPEN_TIMEOUT, key="{F7}", key_label="F7",
                       fallback_key: str | None = None):
    """Bấm phím tắt mở mẫu in (mặc định F7; Ctrl+F3 là key="^{F3}").

    Nếu có `fallback_key` mà sau 20s chưa thấy mẫu in thì bấm thêm phím đó.
    """
    pid = voucher_win.wrapper_object().element_info.process_id
    before = {w.handle for w in bravo_windows(pid)}
    voucher_win.set_focus()
    print(f"  Chờ {BEFORE_F7_WAIT:g}s cho màn hình chứng từ tải xong rồi bấm {key_label}")
    time.sleep(BEFORE_F7_WAIT)
    voucher_win.set_focus()    # lấy lại focus phòng khi bị cửa sổ khác chiếm trong lúc chờ
    send_keys(key)
    print(f"Đã bấm {key_label}")
    # F7 có 2 kiểu: mở cửa sổ mẫu in mới (kế toán: AccDocViewer_<mã>, nhân sự: khác),
    # hoặc chuyển chính cửa sổ chứng từ sang "Xem trước khi in" (vd HRM_ABT).
    # Nhận diện chung theo nút "Quay lại" trên thanh công cụ.
    desk = Desktop(backend="uia")
    before.discard(voucher_win.wrapper_object().handle)

    def is_preview(w):
        if w.handle in before:
            return False
        if w.element_info.automation_id.startswith("AccDocViewer"):
            return True
        try:
            return desk.window(handle=w.handle).child_window(
                title="Quay lại", control_type="Button").exists(timeout=0)
        except Exception:
            return False

    if fallback_key:
        try:
            win = wait_top_window(pid, is_preview, timeout=min(20, timeout), what="màn hình mẫu in")
        except TimeoutError:
            print(f"  {key_label} chưa mở mẫu in -> bấm thêm {fallback_key}")
            voucher_win.set_focus()
            send_keys(fallback_key)
            win = wait_top_window(pid, is_preview, timeout=timeout, what="màn hình mẫu in")
    else:
        win = wait_top_window(pid, is_preview, timeout=timeout, what="màn hình mẫu in")
    # Chờ thanh công cụ dựng xong (dựng sau khung cửa sổ). Mẫu in mở bằng F7 có nút
    # "Quay lại"; mẫu in mở bằng Ctrl+F3 không có, chỉ có menu "Báo cáo".
    def toolbar_ready():
        return (win.child_window(title="Quay lại", control_type="Button").exists(timeout=0)
                or win.child_window(auto_id="menuStrip1").child_window(
                    title="Báo cáo", control_type="Button").exists(timeout=0))

    poll(timeout, 0.5, toolbar_ready, "thanh công cụ mẫu in")
    print(f"Đã mở: {win.window_text()}")
    maximize(win)
    return win


def maximize(win):
    """Phóng to cửa sổ (Maximize) để mẫu in hiển thị đầy đủ trước khi chụp."""
    hwnd = win.wrapper_object().handle
    if win32gui.GetWindowPlacement(hwnd)[1] != win32con.SW_SHOWMAXIMIZED:
        win32gui.ShowWindow(hwnd, win32con.SW_MAXIMIZE)
        time.sleep(1.0)
    print("  Đã phóng to cửa sổ mẫu in")


def go_back(preview, timeout=15):
    """Bấm nút 'Quay lại' trên thanh công cụ mẫu in.

    Thành công khi cửa sổ mẫu in đóng, hoặc (mẫu in hiện ngay trong cửa sổ chứng từ)
    khi nút 'Quay lại' biến mất vì màn hình đã về danh sách.
    """
    preview.set_focus()
    back_btn = preview.child_window(title="Quay lại", control_type="Button")
    back_btn.wrapper_object().click_input()
    print("  Đã bấm Quay lại")

    def returned():
        if not preview.exists(timeout=0):
            return True
        return not back_btn.exists(timeout=0)

    try:
        poll(timeout, 0.5, returned, "màn hình rời khỏi mẫu in")
        print("  Đã rời màn hình mẫu in")
    except TimeoutError:
        print("  (cửa sổ mẫu in vẫn còn sau khi bấm Quay lại)")


def wait_rendered(preview):
    """Chờ tối thiểu RENDER_WAIT giây, rồi chờ Bravo hết bận CPU (mẫu in dựng xong)."""
    time.sleep(RENDER_WAIT)
    pid = preview.wrapper_object().element_info.process_id
    try:
        Application(backend="uia").connect(process=pid).wait_cpu_usage_lower(
            threshold=5, timeout=RENDER_TIMEOUT, usage_interval=0.5)
    except Exception:
        print("  (Bravo vẫn bận sau thời gian chờ, chụp luôn)")


def capture_all_tabs(preview, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    strip = preview.child_window(auto_id="tabStripSubLayout", control_type="ToolBar")
    wait_rendered(preview)
    tabs = []
    if strip.exists(timeout=5):
        tabs = [b.window_text() for b in strip.children(control_type="Button") if b.window_text()]
    if not tabs:
        # Chứng từ chỉ có một mẫu in: không có thanh tab, chụp luôn màn hình hiện tại.
        path = out_dir / "01_mau_in.png"
        capture_window(preview.handle, path)
        print(f"  Không có thanh tab, chụp 1 ảnh -> {path}")
        return [path]
    print(f"Tìm thấy {len(tabs)} tab mẫu in: {tabs}")

    saved = []
    for i, name in enumerate(tabs, 1):
        preview.set_focus()
        strip.child_window(title=name, control_type="Button").click_input()
        wait_rendered(preview)
        path = out_dir / f"{i:02d}_{slug(name)}.png"
        capture_window(preview.handle, path)
        print(f"  [{i}/{len(tabs)}] {name} -> {path}")
        saved.append(path)
    return saved


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", default="PT", help="mã gõ vào ô tìm kiếm menu (mặc định PT)")
    ap.add_argument("--out", default=r"D:\Anh_Test_Render", help="thư mục gốc lưu ảnh")
    ap.add_argument("--pid", type=int, help="chỉ dùng phiên Bravo có process id này (khi mở nhiều phiên)")
    args = ap.parse_args()

    main_win = find_main_window(args.pid)
    if main_win is None:
        print("Chưa có phiên Bravo đã đăng nhập -> đăng nhập")
        login()
        main_win = poll(OPEN_TIMEOUT, 1, find_main_window, "phiên Bravo đã đăng nhập")
    print(f"Dùng phiên Bravo pid={main_win.wrapper_object().element_info.process_id}")

    voucher = open_voucher_by_code(main_win, args.code)
    preview = open_print_preview(voucher)

    out_dir = Path(args.out) / f"{args.code}_{datetime.now():%Y%m%d_%H%M%S}"
    saved = capture_all_tabs(preview, out_dir)
    print(f"Xong: {len(saved)} ảnh trong {out_dir}")


if __name__ == "__main__":
    main()
