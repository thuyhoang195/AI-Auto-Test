"""Đăng nhập Bravo10 WinApp bằng pywinauto.

Cách dùng:
    .venv\\Scripts\\python bravo_login.py              # mở app (nếu cần) và đăng nhập
    .venv\\Scripts\\python bravo_login.py --no-submit  # chỉ điền tên đăng nhập, không bấm Đăng nhập

Các bước: điền tên đăng nhập -> điền mật khẩu -> bấm nút "Đăng nhập" -> chờ màn hình chính.

Thông tin đọc từ file .env ở thư mục gốc repo:
    BRAVO_WIN_EXE=D:\\v10.9.8.0\\Bravo10.exe
    BRAVO_WIN_USERNAME=...
    BRAVO_WIN_PASSWORD=...
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from pywinauto import Desktop
from pywinauto.application import Application
from pywinauto.keyboard import send_keys
from waiting import poll

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

EXE = os.getenv("BRAVO_WIN_EXE", r"D:\v10.9.8.0\Bravo10.exe")
USERNAME = os.getenv("BRAVO_WIN_USERNAME", "")
PASSWORD = os.getenv("BRAVO_WIN_PASSWORD", "")

LAUNCH_TIMEOUT = 90   # giây chờ form đăng nhập hiện ra
LOGIN_TIMEOUT = 120   # giây chờ vào được màn hình chính


def find_login_window():
    """Trả về cửa sổ Bravo đang hiển thị form đăng nhập (có ô txtUserName), hoặc None."""
    desktop = Desktop(backend="uia")
    for w in desktop.windows(title_re=r"^Bravo 10.*", visible_only=True):
        spec = desktop.window(handle=w.handle)
        try:
            if spec.child_window(auto_id="txtUserName", control_type="Edit").exists(timeout=0):
                return spec
        except Exception as e:
            print(f"Bỏ qua cửa sổ {w.window_text()!r}: {e}")
    return None


def launch_and_get_login_window():
    win = find_login_window()
    if win is not None:
        print("Đã có sẵn form đăng nhập, dùng luôn.")
        return win

    # Bravo10.exe chỉ là launcher: nó bung bản thật ra %TEMP% rồi chạy tiến trình khác,
    # nên không bám theo process vừa start mà dò cửa sổ đăng nhập trên Desktop.
    print(f"Khởi chạy {EXE}")
    Application(backend="uia").start(EXE, work_dir=str(Path(EXE).parent), wait_for_idle=False)
    try:
        return poll(LAUNCH_TIMEOUT, 1, find_login_window)
    except TimeoutError:
        sys.exit(f"Không thấy form đăng nhập sau {LAUNCH_TIMEOUT}s")


def login(submit: bool = True):
    if not USERNAME:
        sys.exit("Thiếu BRAVO_WIN_USERNAME trong .env")
    if submit and not PASSWORD:
        sys.exit("Thiếu BRAVO_WIN_PASSWORD trong .env")

    win = launch_and_get_login_window()
    win.set_focus()
    pid = win.wrapper_object().element_info.process_id

    user = win.child_window(auto_id="txtUserName", control_type="Edit")
    pwd = win.child_window(auto_id="PART_PasswordBox", control_type="Edit")

    user.wait("visible enabled", timeout=30)
    user.set_edit_text(USERNAME)
    print(f"Đã điền tên đăng nhập: {USERNAME}")

    if not submit:
        print("--no-submit: dừng trước khi nhập mật khẩu.")
        return win

    # PasswordBox của WPF không nhận ValuePattern -> gõ phím thật.
    win.set_focus()
    pwd.click_input()
    send_keys("^a{BACKSPACE}", pause=0.02)
    send_keys(escape_keys(PASSWORD), with_spaces=True, with_tabs=False,
              with_newlines=False, pause=0.02)
    print("Đã điền mật khẩu")

    click_login_button(win)
    print("Đã bấm Đăng nhập, chờ vào màn hình chính...")

    desktop = Desktop(backend="uia")

    def main_window():
        # Tên UIA của cửa sổ chính chỉ là "Bravo 10" (không có "» Màn hình cá nhân"
        # như thanh tiêu đề), nên nhận theo auto_id MainWindow + thanh menu menuStrip1.
        for w in desktop.windows(process=pid, visible_only=True):
            if w.element_info.automation_id == "MainWindow":
                spec = desktop.window(handle=w.handle)
                if spec.child_window(auto_id="menuStrip1").exists(timeout=0):
                    return spec
        return None

    try:
        main = poll(LOGIN_TIMEOUT, 1, main_window, "màn hình chính")
    except TimeoutError:
        sys.exit("Đăng nhập không thành công (hết thời gian chờ màn hình chính)")
    print("Đăng nhập thành công")
    return main


def escape_keys(text: str) -> str:
    """Bọc ký tự đặc biệt của send_keys (+ ^ % ~ ( ) { } [ ]) để gõ đúng nguyên văn."""
    return "".join("{%s}" % c if c in "+^%~(){}[]" else c for c in text)


def find_login_button(win):
    """Nút 'Đăng nhập' là nút tách đôi (split button) WPF: phần bấm chính không lộ ra
    dạng Button, chỉ có nhãn Text 'Đăng nhập' nằm trên nó (mũi tên bên phải là PART_Arrow).
    Bấm vào giữa nhãn chữ là bấm vào nút."""
    return win.child_window(title="Đăng nhập", control_type="Text")


def click_login_button(win):
    btn = find_login_button(win)
    btn.wait("visible", timeout=10)
    btn.click_input()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-submit", action="store_true", help="chỉ điền tên đăng nhập, không đăng nhập")
    login(submit=not ap.parse_args().no_submit)
