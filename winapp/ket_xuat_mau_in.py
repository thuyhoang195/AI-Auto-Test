"""Kết xuất mẫu in ra Word và PDF trên Bravo10 WinApp (bản desktop của
tests/print/ket-xuat-mau-in.spec.ts).

Với mỗi chứng từ trong Excel (mặc định cột A, Sheet3 của D:\\Anh_Test_Render\\Groupincolumn.xlsx):
    1. Gõ giá trị cột A (tên chứng từ) ở ô tìm kiếm menu để mở chứng từ; cột B (mã)
       dùng để nhận đúng cửa sổ và đặt tên thư mục.
    2. Bấm Ctrl+F3 để mở màn hình mẫu in (không dùng F7: màn F7 'Xem trước khi in' không có
       menu Báo cáo >> Kết xuất).
    3. Với từng tab mẫu in: Báo cáo >> Kết xuất, chọn Word, bấm "Bắt đầu thực hiện", lưu file,
       "Thoát ra"; rồi làm lại với PDF.
    4. Bấm "Quay lại".

Thông tin đăng nhập lấy từ .env ở thư mục gốc repo (BRAVO_WIN_EXE, BRAVO_WIN_USERNAME,
BRAVO_WIN_PASSWORD), giống bravo_login.py.

Cách dùng (trong thư mục winapp):
    .venv\\Scripts\\python -X utf8 ket_xuat_mau_in.py
    .venv\\Scripts\\python -X utf8 ket_xuat_mau_in.py --start 1 --limit 1        # chạy thử 1 mã
    .venv\\Scripts\\python -X utf8 ket_xuat_mau_in.py --formats pdf --no-all-tabs
    .venv\\Scripts\\python -X utf8 ket_xuat_mau_in.py --explore                  # chỉ dò giao diện

Kết quả: <out>\\WinExport_Run_<yyyyMMdd_HHmmss>\\<STT>_<mã>\\NN_<tab>.docx|.pdf và ket_qua.csv.
Khi không tìm thấy control nào trong hộp thoại Kết xuất, script ghi cây control ra
cay_control_*.txt trong thư mục của mã đó để chỉnh selector.
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import shutil
import time
import traceback
from datetime import datetime
from pathlib import Path

import win32con
import win32gui
from PIL import ImageGrab
from pywinauto import Desktop
from pywinauto.keyboard import send_keys

from bravo_login import login
from mau_in_hang_loat import DEFAULT_EXCEL, close_new_windows, read_items
from print_preview_phieu_thu import (
    OPEN_TIMEOUT,
    bravo_windows,
    find_main_window,
    go_back,
    BEFORE_F7_WAIT,
    maximize,
    open_voucher_by_code,
    slug,
    wait_rendered,
)
from waiting import poll

EXPORT_TIMEOUT = 180   # giây chờ một lần kết xuất xong

# Nhãn ô định dạng trên web: "Microsoft Word 2007 Workbook", "PDF Documnet".
# Ô định dạng trong hộp thoại là Pane có auto_id Docx / Pdf ("Word 2007 Document", "PDF Document").
FORMATS = {
    "word": {"aid": "Docx", "pattern": re.compile(r"word 2007", re.I), "ext": ".docx", "label": "Word"},
    "pdf": {"aid": "Pdf", "pattern": re.compile(r"pdf", re.I), "ext": ".pdf", "label": "PDF"},
}

REPORT_MENU = "Báo cáo"
EXPORT_ITEM = re.compile(r"kết xuất", re.I)          # web: "7. Kết xuất..."
EXPORT_FORM_ID = "BravoExportForm"                   # tiêu đề "Kết xuất / <tên mẫu in>"
EXECUTE_ID, EXECUTE_NAME = "btnExecute", re.compile(r"^\s*bắt đầu", re.I)
EXIT_ID, EXIT_NAME = "btnExit", re.compile(r"^\s*thoát", re.I)
DONE_TEXT = re.compile(r"đã thực hiện xong", re.I)
ERROR_TEXT = re.compile(r"\blỗi\b|error|exception|không thể", re.I)

# Tuỳ chọn trong hộp thoại Kết xuất (CheckBox): auto_id -> trạng thái mong muốn.
EXPORT_OPTIONS = {
    "chkExportAllPrintingForms": False,   # kết xuất từng tab riêng, không gộp mọi mẫu in
    "chkOverwrite": True,                 # chạy lại không bị hỏi ghi đè
    "chkSendEmailWhenCompleted": False,
    "chkOpenFileWhenCompleted": False,    # không bật Word / trình đọc PDF sau mỗi file
    "chkCloseWhenCompleted": False,       # giữ hộp thoại để kiểm tra rồi tự bấm Thoát ra
}


# ---------------------------------------------------------------- tiện ích ---
def find_desc(root, name=None, auto_id=None, types=None):
    """Control con đầu tiên (đang hiển thị) khớp tên (regex) / auto_id / loại control."""
    for c in root.descendants():
        ei = c.element_info
        if types and ei.control_type not in types:
            continue
        if auto_id and ei.automation_id != auto_id:
            continue
        if name is not None and not (ei.name and name.search(ei.name)):
            continue
        try:
            if not c.is_visible():
                continue
        except Exception:
            pass
        return c
    return None


def dump_tree(root, path: Path, depth=15):
    """Ghi cây control ra file để tìm selector."""
    lines = []

    def walk(e, d=0):
        if d > depth:
            return
        ei = e.element_info
        r = ei.rectangle
        lines.append("  " * d + f"{ei.control_type} name={ei.name!r} aid={ei.automation_id!r} "
                     f"cls={ei.class_name!r} rect=({r.left},{r.top},{r.right},{r.bottom})")
        try:
            for c in e.children():
                walk(c, d + 1)
        except Exception:
            pass

    try:
        walk(root.wrapper_object() if hasattr(root, "wrapper_object") else root)
    except Exception as e:
        lines.append(f"(không đọc được cây control: {e})")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"  Đã ghi cây control -> {path}")


class ControlNotFound(RuntimeError):
    pass


def list_tabs(preview) -> list[str]:
    strip = preview.child_window(auto_id="tabStripSubLayout", control_type="ToolBar")
    if not strip.exists(timeout=5):
        return []
    return [b.window_text() for b in strip.children(control_type="Button") if b.window_text()]


def select_tab(preview, name: str):
    """Bấm tab mẫu in ở đáy cửa sổ rồi chờ mẫu in dựng xong."""
    preview.set_focus()
    strip = preview.child_window(auto_id="tabStripSubLayout", control_type="ToolBar")
    strip.child_window(title=name, control_type="Button").click_input()
    print(f"  -> Chuyển sang tab '{name}'")
    wait_rendered(preview)


def close_preview(preview, timeout=15):
    """Rời màn hình mẫu in: bấm 'Quay lại' nếu có (mẫu in F7), không thì đóng cửa sổ
    (mẫu in Ctrl+F3 là cửa sổ AccDocViewer riêng, không có nút Quay lại)."""
    if preview.child_window(title="Quay lại", control_type="Button").exists(timeout=0):
        go_back(preview, timeout)
        return
    hwnd = preview.wrapper_object().handle
    preview.close()
    try:
        # Kiểm tra bằng handle: hỏi UIA về cửa sổ đã huỷ gây COMError.
        poll(timeout, 0.5, lambda: not win32gui.IsWindow(hwnd), "cửa sổ mẫu in đóng lại")
        print("  Đã đóng cửa sổ mẫu in")
    except TimeoutError:
        print("  (cửa sổ mẫu in vẫn còn sau khi đóng)")


def _has_report_menu(spec) -> bool:
    try:
        return spec.child_window(auto_id="menuStrip1").child_window(
            title=REPORT_MENU, control_type="Button").exists(timeout=0)
    except Exception:
        return False


def _is_f7_screen(spec) -> bool:
    """Màn 'Xem trước khi in' của F7: có nút 'Quay lại', không có menu Báo cáo."""
    try:
        return (spec.child_window(title="Quay lại", control_type="Button").exists(timeout=0)
                and not _has_report_menu(spec))
    except Exception:
        return False


def open_ctrl_f3(voucher_win, timeout=OPEN_TIMEOUT, retry_after=25):
    """Bấm Ctrl+F3 ở màn hình chứng từ, trả về cửa sổ mẫu in có menu 'Báo cáo'.

    Không bao giờ bấm F7. Cửa sổ mẫu in (AccDocViewer_*) còn sót từ lần trước được đóng
    trước, để Ctrl+F3 luôn mở cửa sổ mới. Nếu sau `retry_after` giây chưa thấy gì
    (thường do phím bấm khi cửa sổ chưa nhận focus) thì bấm Ctrl+F3 thêm một lần.
    Nếu Bravo lại mở màn F7 'Xem trước khi in' thì báo lỗi, không kết xuất nhầm màn đó.
    """
    desk = Desktop(backend="uia")
    pid = voucher_win.wrapper_object().element_info.process_id
    voucher_hwnd = voucher_win.wrapper_object().handle

    for w in bravo_windows(pid):
        if w.element_info.automation_id.startswith("AccDocViewer"):
            print(f"  Đóng cửa sổ mẫu in còn sót: {w.window_text()}")
            try:
                desk.window(handle=w.handle).close()
                poll(10, 0.5, lambda h=w.handle: not win32gui.IsWindow(h), "mẫu in cũ đóng lại")
            except Exception:
                pass
    before = {w.handle for w in bravo_windows(pid)}

    def press():
        voucher_win.set_focus()
        send_keys("^{F3}")
        print("  Đã bấm Ctrl+F3")

    print(f"  Chờ {BEFORE_F7_WAIT:g}s cho màn hình chứng từ tải xong rồi bấm Ctrl+F3")
    time.sleep(BEFORE_F7_WAIT)
    press()

    def probe():
        for w in bravo_windows(pid):
            aid = w.element_info.automation_id
            if w.handle in before and w.handle != voucher_hwnd:
                continue
            spec = desk.window(handle=w.handle)
            if _is_f7_screen(spec):
                return ("F7", spec)
            if w.handle != voucher_hwnd and (aid.startswith("AccDocViewer") or _has_report_menu(spec)):
                return ("OK", spec)
        return None

    deadline = time.monotonic() + timeout
    retried = False
    while True:
        found = probe()
        if found:
            break
        if not retried and time.monotonic() > deadline - timeout + retry_after:
            print(f"  Sau {retry_after}s chưa thấy mẫu in -> bấm lại Ctrl+F3")
            press()
            retried = True
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Hết {timeout}s mà Ctrl+F3 không mở màn hình mẫu in")
        time.sleep(0.5)

    kind, win = found
    if kind == "F7":
        # Thanh công cụ dựng dần: chờ thêm xem menu 'Báo cáo' có hiện ra không.
        try:
            poll(5, 0.5, lambda: _has_report_menu(win), "menu 'Báo cáo'")
            kind = "OK"
        except TimeoutError:
            pass
    if kind == "F7":
        raise RuntimeError(f"Ctrl+F3 mở màn 'Xem trước khi in' (kiểu F7): {win.window_text()} "
                           "- màn này không có Báo cáo >> Kết xuất")
    poll(timeout, 0.5, lambda: _has_report_menu(win), "menu 'Báo cáo' trên màn hình mẫu in")
    print(f"Đã mở: {win.window_text()}")
    maximize(win)
    return win


# --------------------------------------------------------- hộp thoại kết xuất ---
class ExportDialog:
    """Báo cáo >> Kết xuất trên cửa sổ mẫu in, chọn định dạng, thực hiện, lưu file."""

    def __init__(self, preview, debug_dir: Path):
        self.preview = preview
        self.pid = preview.wrapper_object().element_info.process_id
        self.debug_dir = debug_dir
        self.desk = Desktop(backend="uia")

    # -- mở ---------------------------------------------------------------
    def _menu_item(self, baseline: set[int] = frozenset()):
        """Mục 'Kết xuất' trong menu thả xuống: chỉ tìm ở popup mới mở (không nằm trong
        `baseline`), tránh bấm nhầm nút "Kết xuất" trên cửa sổ chứng từ."""
        for w in self.desk.windows(process=self.pid, visible_only=True):
            if w.handle in baseline:
                continue
            item = find_desc(w, name=EXPORT_ITEM, types=("MenuItem", "Button", "ListItem", "Text"))
            if item is not None:
                return item
        return find_desc(self.preview, name=EXPORT_ITEM, types=("MenuItem",))

    def find_form(self):
        try:
            spec = self.preview.child_window(auto_id=EXPORT_FORM_ID)
            if spec.exists(timeout=0):
                return spec
        except Exception:
            pass
        for w in bravo_windows(self.pid):
            if w.element_info.automation_id == EXPORT_FORM_ID or w.window_text().startswith("Kết xuất"):
                return self.desk.window(handle=w.handle)
        return None

    def open(self, timeout=30):
        self.preview.set_focus()
        menu = self.preview.child_window(auto_id="menuStrip1").child_window(
            title=REPORT_MENU, control_type="Button")
        baseline = {w.handle for w in self.desk.windows(process=self.pid, visible_only=True)}
        menu.click_input()
        try:
            item = poll(8, 0.4, lambda: self._menu_item(baseline), "mục 'Kết xuất' trong menu Báo cáo")
            item.click_input()
        except TimeoutError:
            # Menu không lộ qua UIA: đi bằng bàn phím (web đánh số "7. Kết xuất...").
            print("  Không thấy mục 'Kết xuất' qua UIA -> bấm phím 7")
            send_keys("7")
        try:
            form = poll(timeout, 0.5, self.find_form, "hộp thoại Kết xuất")
        except TimeoutError:
            send_keys("{ESC}")
            dump_tree(self.preview, self.debug_dir / "cay_control_mau_in.txt")
            raise
        self.form = form
        self._find_button(EXECUTE_ID, EXECUTE_NAME, "Bắt đầu thực hiện", timeout=timeout)
        print(f"  Đã mở: {form.window_text()}")
        self.maximize()
        return form

    def maximize(self):
        """Phóng to hộp thoại Kết xuất (Maximize) để thấy đủ các lựa chọn và tuỳ chọn."""
        hwnd = self.form.wrapper_object().handle
        if win32gui.GetWindowPlacement(hwnd)[1] != win32con.SW_SHOWMAXIMIZED:
            win32gui.ShowWindow(hwnd, win32con.SW_MAXIMIZE)
            try:
                poll(5, 0.3, lambda: win32gui.GetWindowPlacement(hwnd)[1] == win32con.SW_SHOWMAXIMIZED,
                     "hộp thoại Kết xuất phóng to")
            except TimeoutError:
                # Form không nhận ShowWindow: dùng nút Maximize trên thanh tiêu đề.
                btn = self.form.child_window(title="Maximize", control_type="Button")
                if btn.exists(timeout=0):
                    btn.click_input()
            time.sleep(0.5)                       # chờ bố cục dựng lại theo kích thước mới
        print("  Đã phóng to hộp thoại Kết xuất")

    # -- chọn / thực hiện -------------------------------------------------
    def _find_button(self, aid, name, what, timeout=10):
        def probe():
            return (find_desc(self.form, auto_id=aid)
                    or find_desc(self.form, name=name, types=("Button", "MenuItem", "Hyperlink")))
        try:
            return poll(timeout, 0.5, probe, f"nút '{what}'")
        except TimeoutError:
            dump_tree(self.form, self.debug_dir / "cay_control_ket_xuat.txt")
            raise ControlNotFound(f"Không thấy nút '{what}' trong hộp thoại Kết xuất")

    def select_format(self, fmt: str):
        spec = FORMATS[fmt]
        opt = (find_desc(self.form, auto_id=spec["aid"])
               or find_desc(self.form, name=spec["pattern"],
                            types=("Pane", "ListItem", "Button", "RadioButton", "Text")))
        if opt is None:
            dump_tree(self.form, self.debug_dir / "cay_control_ket_xuat.txt")
            raise ControlNotFound(f"Không thấy ô định dạng {spec['label']}")
        opt.click_input()
        # Nhãn đuôi file cạnh ô tên file đổi theo định dạng đã chọn (".DOCX", ".PDF").
        want = spec["ext"].upper()

        def ext_ok():
            lbl = find_desc(self.form, auto_id="lblExtension")
            return lbl is None or lbl.window_text().strip().upper() == want

        try:
            poll(5, 0.3, ext_ok, f"nhãn đuôi file {want}")
        except TimeoutError:
            opt.click_input()                     # bấm lại một lần
            poll(5, 0.3, ext_ok, f"nhãn đuôi file {want}")
        print(f"  Chọn định dạng: {opt.element_info.name}")

    def set_options(self):
        for aid, want in EXPORT_OPTIONS.items():
            cb = find_desc(self.form, auto_id=aid)
            if cb is None:
                continue
            try:
                if bool(cb.get_toggle_state()) != want:
                    cb.toggle()
                    print(f"  Tuỳ chọn {cb.element_info.name!r}: {'bật' if want else 'tắt'}")
            except Exception as e:
                print(f"  (không đổi được tuỳ chọn {aid}: {e})")

    def export_dir(self) -> Path | None:
        """Thư mục kết xuất hiện ở nhãn lblExportPath dạng 'A: » Thư mục » Con'."""
        lbl = find_desc(self.form, auto_id="lblExportPath")
        text = lbl.window_text().strip() if lbl is not None else ""
        if not re.match(r"^[A-Za-z]:", text):
            return None
        parts = [x.strip() for x in text.split("»")]
        return Path(parts[0] + "\\", *parts[1:])

    def _set_path_field(self, target: Path) -> Path | None:
        """Ghi tên file vào ô txtFileName (đuôi file Bravo tự thêm theo định dạng).

        Nếu ô đang chứa đường dẫn đầy đủ thì ghi đường dẫn đích đầy đủ; nếu chỉ chứa
        tên file thì ghi tên, file sẽ nằm trong thư mục kết xuất của Bravo. Trả về đường dẫn
        Bravo dự kiến tạo ra."""
        edit = find_desc(self.form, auto_id="txtFileName", types=("Edit",))
        if edit is None:
            return None
        try:
            value = edit.get_value()
        except Exception:
            value = edit.window_text()
        value = (value or "").strip()
        if re.match(r"^[A-Za-z]:\\|^\\\\", value):
            new, expected = str(target.with_suffix("")), target
        else:
            d = self.export_dir()
            new, expected = target.stem, (d / target.name if d else None)
        edit.set_edit_text(new)
        print(f"  Tên file: {value!r} -> {new!r}")
        return expected

    def _save_dialog(self):
        """Hộp thoại Save As của Windows (#32770 có ô tên file auto_id=1001)."""
        for w in self.desk.windows(process=self.pid, visible_only=True):
            if w.element_info.class_name == "#32770":
                spec = self.desk.window(handle=w.handle)
                edit = spec.child_window(auto_id="1001", control_type="Edit")
                if edit.exists(timeout=0):
                    return spec, edit
        return None

    def _message_box(self):
        """Hộp thoại thông báo (#32770 không có ô tên file): trả về (cửa sổ, nội dung)."""
        for w in self.desk.windows(process=self.pid, visible_only=True):
            if w.element_info.class_name == "#32770":
                spec = self.desk.window(handle=w.handle)
                if spec.child_window(auto_id="1001", control_type="Edit").exists(timeout=0):
                    continue
                texts = [t.window_text() for t in spec.descendants(control_type="Text") if t.window_text()]
                return spec, " | ".join(texts) or w.window_text()
        return None

    def execute(self, fmt: str, target: Path, timeout=EXPORT_TIMEOUT) -> Path:
        ext = FORMATS[fmt]["ext"]
        target.parent.mkdir(parents=True, exist_ok=True)
        self.set_options()
        expected = self._set_path_field(target)
        started = time.time()
        self._find_button(EXECUTE_ID, EXECUTE_NAME, "Bắt đầu thực hiện").click_input()
        print("  Đã bấm Bắt đầu thực hiện")

        saved_via_dialog = False

        def progress():
            nonlocal saved_via_dialog
            dlg = self._save_dialog()
            if dlg:
                win, edit = dlg
                edit.set_edit_text(str(target))
                time.sleep(0.3)
                win.set_focus()
                send_keys("{ENTER}")
                saved_via_dialog = True
                print(f"  Hộp Save As: lưu -> {target}")
                time.sleep(1.0)
                box = self._message_box()               # "đã có file, ghi đè?" -> Yes
                if box and re.search(r"replace|ghi đè|already exists|đã tồn tại", box[1], re.I):
                    send_keys("%y")
                return None
            box = self._message_box()
            if box:
                win, text = box
                if ERROR_TEXT.search(text):
                    win.close()
                    raise RuntimeError(f"Bravo báo lỗi khi kết xuất: {text}")
                print(f"  Thông báo: {text} -> đóng")
                win.close()
            for f in (target, expected):
                if f is not None and f.exists() and f.stat().st_size > 0 and f.stat().st_mtime >= started - 1:
                    return True
            try:
                if find_desc(self.form, name=DONE_TEXT) is not None:
                    return True
            except Exception:
                return self.find_form() is None      # hộp thoại tự đóng khi xong
            return None

        poll(timeout, 1.0, progress, "'Đã thực hiện xong'")
        print("  Đã thực hiện xong")
        out = self._collect_file(target, ext, started, saved_via_dialog, expected)
        return out

    def _collect_file(self, target: Path, ext: str, started: float, via_dialog: bool,
                      expected: Path | None = None) -> Path:
        """Trả về file kết xuất ở `target`. Bravo lưu chỗ khác thì chuyển / chép về `target`."""
        def fresh(f):
            return f.exists() and f.stat().st_size > 0 and f.stat().st_mtime >= started - 1

        try:
            poll(15 if via_dialog else 5, 0.5,
                 lambda: fresh(target) or (expected is not None and fresh(expected)), f"file {target.name}")
        except TimeoutError:
            pass
        if fresh(target):
            return target
        if expected is not None and expected != target and fresh(expected):
            time.sleep(1.0)                        # chờ Bravo ghi xong file
            shutil.move(str(expected), str(target))
            print(f"  Chuyển {expected} -> {target}")
            return target
        home = Path(os.path.expanduser("~"))
        dirs = [target.parent, home / "Downloads", home / "Documents", home / "Desktop",
                Path(os.environ.get("TEMP", home))]
        d = self.export_dir() if self.find_form() is not None else None
        if d is not None:
            dirs.insert(0, d)
        newest = None
        for d in dirs:
            if not d.is_dir():
                continue
            for f in d.glob(f"*{ext}"):
                try:
                    m = f.stat().st_mtime
                except OSError:
                    continue
                if m >= started - 1 and (newest is None or m > newest[0]):
                    newest = (m, f)
        if newest is None:
            raise RuntimeError(f"Kết xuất xong nhưng không tìm thấy file {ext} nào mới tạo")
        shutil.copy2(newest[1], target)
        print(f"  File Bravo tạo ở {newest[1]} -> chép về {target}")
        return target

    def exit(self, timeout=15):
        if self.find_form() is None:
            return
        try:
            self._find_button(EXIT_ID, EXIT_NAME, "Thoát ra", timeout=5).click_input()
        except Exception:
            try:
                self.form.close()
            except Exception:
                pass
        try:
            poll(timeout, 0.5, lambda: self.find_form() is None, "hộp thoại Kết xuất đóng lại")
        except TimeoutError:
            print("  (hộp thoại Kết xuất vẫn còn, đóng cưỡng bức)")
            try:
                self.form.close()
            except Exception:
                pass

    def export_to(self, fmt: str, target: Path) -> Path:
        self.open()
        try:
            self.select_format(fmt)
            return self.execute(fmt, target)
        finally:
            self.exit()


# ------------------------------------------------------------------ luồng chính ---
def export_item(main, item: dict, run_dir: Path, n: int, formats: list[str], all_tabs: bool,
                open_timeout: int) -> dict:
    out_dir = run_dir / f"{n:03d}_{slug(item['code'] or item['value'])}"
    # Gõ giá trị cột A (tên chứng từ) vào ô tìm kiếm; mã cột B dùng để nhận đúng cửa sổ.
    voucher = open_voucher_by_code(main, item["value"], name=item["value"],
                                   timeout=open_timeout, voucher_code=item["code"] or None)
    title = voucher.window_text()
    preview = open_ctrl_f3(voucher, timeout=open_timeout)
    wait_rendered(preview)
    tabs = list_tabs(preview)
    if not all_tabs:
        tabs = []                                  # chỉ tab đang hiện
    print(f"  {len(tabs) or 1} tab x {len(formats)} định dạng: {tabs or ['(tab đang hiện)']}")

    dialog = ExportDialog(preview, out_dir)
    files, errors = [], []
    plan = list(enumerate(tabs, 1)) or [(1, "mau_in")]
    stop = False
    for i, tab in plan:
        if stop:
            break
        if tabs:
            select_tab(preview, tab)
        for fmt in formats:
            target = out_dir / f"{i:02d}_{slug(tab)}{FORMATS[fmt]['ext']}"
            print(f"  [{i}/{len(plan)}] {tab} -> {FORMATS[fmt]['label']}")
            try:
                files.append(dialog.export_to(fmt, target))
                print(f"    OK {target} ({target.stat().st_size:,} byte)")
            except Exception as e:
                msg = f"{tab}/{fmt}: {type(e).__name__}: {e}"
                errors.append(msg)
                print(f"    LỖI {msg}")
                out_dir.mkdir(parents=True, exist_ok=True)
                ImageGrab.grab().save(out_dir / f"loi_{i:02d}_{fmt}.png")
                if isinstance(e, ControlNotFound) and not files:
                    # Selector sai ngay lần đầu: các lần sau cũng hỏng, dừng mã này.
                    stop = True
                    break
    close_preview(preview)
    need = len(plan) * len(formats)
    status = "OK" if len(files) == need else ("MOT_PHAN" if files else "LOI")
    return {"title": title, "status": status, "files": len(files), "need": need,
            "dir": out_dir, "errors": "; ".join(errors)}


def explore(main):
    """Mở mẫu in đang có (hoặc bấm Báo cáo trên cửa sổ AccDocViewer đầu tiên), ghi cây control
    của menu và hộp thoại Kết xuất ra thư mục hiện tại. Không bấm Bắt đầu thực hiện."""
    pid = main.wrapper_object().element_info.process_id
    desk = Desktop(backend="uia")
    previews = [w for w in bravo_windows(pid) if w.element_info.automation_id.startswith("AccDocViewer")]
    if not previews:
        raise SystemExit("Hãy mở sẵn một màn hình mẫu in (Ctrl+F3) rồi chạy lại --explore")
    preview = desk.window(handle=previews[0].handle)
    out = Path.cwd() / f"explore_{datetime.now():%Y%m%d_%H%M%S}"
    dump_tree(preview, out / "1_mau_in.txt")
    preview.set_focus()
    baseline = {w.handle for w in desk.windows(process=pid, visible_only=True)}
    preview.child_window(auto_id="menuStrip1").child_window(title=REPORT_MENU, control_type="Button").click_input()
    time.sleep(1.5)
    ImageGrab.grab().save(out / "2_menu_bao_cao.png")
    for k, w in enumerate(desk.windows(process=pid, visible_only=True)):
        dump_tree(w, out / f"2_menu_popup_{k}.txt")
    dlg = ExportDialog(preview, out)
    item = dlg._menu_item(baseline)
    if item is None:
        send_keys("{ESC}")
        print("Không thấy mục Kết xuất qua UIA; xem ảnh 2_menu_bao_cao.png")
        return
    item.click_input()
    form = poll(30, 0.5, dlg.find_form, "hộp thoại Kết xuất")
    time.sleep(2)
    dump_tree(form, out / "3_ket_xuat.txt")
    ImageGrab.grab().save(out / "3_ket_xuat.png")
    print(f"Xong. Gửi thư mục {out} để chỉnh selector. Hộp thoại Kết xuất vẫn để mở.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--excel", default=DEFAULT_EXCEL)
    ap.add_argument("--sheet", default="3", help="số thứ tự (1, 2, 3...) hoặc tên sheet")
    ap.add_argument("--col", default="A", help="cột chứa giá trị gõ vào ô tìm kiếm (tên chứng từ)")
    ap.add_argument("--code-col", default="B",
                    help="cột mã chứng từ (nhận cửa sổ, đặt tên thư mục), '' để bỏ")
    ap.add_argument("--formats", default="word,pdf", help="word,pdf | word | pdf")
    ap.add_argument("--no-all-tabs", action="store_true", help="chỉ kết xuất tab mẫu in đang hiện")
    ap.add_argument("--start", type=int, default=1, help="bắt đầu từ mã thứ mấy (tính từ 1)")
    ap.add_argument("--limit", type=int, default=0, help="chỉ chạy N mã (0 = tất cả)")
    ap.add_argument("--out", default=r"D:\Anh_Test_Render")
    ap.add_argument("--pid", type=int, help="chỉ dùng phiên Bravo có process id này")
    ap.add_argument("--timeout", type=int, default=OPEN_TIMEOUT, help="giây chờ mở chứng từ / mẫu in")
    ap.add_argument("--explore", action="store_true", help="chỉ dò giao diện Báo cáo >> Kết xuất")
    args = ap.parse_args()

    formats = [f.strip().lower() for f in args.formats.split(",") if f.strip()]
    bad = [f for f in formats if f not in FORMATS]
    if bad:
        raise SystemExit(f"Định dạng không hỗ trợ: {bad} (chỉ có {list(FORMATS)})")

    main_win = find_main_window(args.pid)
    if main_win is None:
        print("Chưa có phiên Bravo đã đăng nhập -> đăng nhập")
        login()
        main_win = poll(OPEN_TIMEOUT, 1, find_main_window, "phiên Bravo đã đăng nhập")
    pid = main_win.wrapper_object().element_info.process_id
    print(f"Dùng phiên Bravo pid={pid}")
    if args.explore:
        explore(main_win)
        return

    # Cột A = giá trị gõ vào ô tìm kiếm, cột B = mã (nhận cửa sổ, đặt tên thư mục).
    items = read_items(args.excel, args.sheet, args.col, args.code_col or None)
    items = items[args.start - 1:]
    if args.limit:
        items = items[:args.limit]

    run_dir = Path(args.out) / f"WinExport_Run_{datetime.now():%Y%m%d_%H%M%S}"
    run_dir.mkdir(parents=True, exist_ok=True)
    report = run_dir / "ket_qua.csv"
    rows = []
    for n, item in enumerate(items, args.start):
        print(f"\n[{n}/{args.start + len(items) - 1}] {item['value']}"
              + (f" ({item['code']})" if item["code"] else ""))
        baseline = {w.handle for w in bravo_windows(pid)}
        t0 = time.time()
        item_dir = run_dir / f"{n:03d}_{slug(item['code'] or item['value'])}"
        try:
            r = export_item(main_win, item, run_dir, n, formats, not args.no_all_tabs, args.timeout)
        except Exception as e:
            r = {"title": "", "status": "LOI", "files": 0, "need": 0, "dir": item_dir,
                 "errors": f"{type(e).__name__}: {e}"}
            print(f"  LỖI: {r['errors']}")
            item_dir.mkdir(parents=True, exist_ok=True)
            ImageGrab.grab().save(item_dir / "loi_man_hinh.png")
            (item_dir / "loi.txt").write_text(traceback.format_exc(), encoding="utf-8")
        finally:
            close_new_windows(pid, baseline)

        rows.append({"STT": n, "Dong_Excel": item["row"], "Ma_chung_tu": item["code"],
                     "Ten_Excel": item["value"], "Ten_chung_tu": r["title"], "Trang_thai": r["status"],
                     "So_file": r["files"], "So_file_can": r["need"], "Giay": round(time.time() - t0, 1),
                     "Thu_muc": str(r["dir"]), "Loi": r["errors"]})
        with report.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    ok = sum(r["Trang_thai"] == "OK" for r in rows)
    print(f"\nXong {len(rows)} mã: {ok} OK, {len(rows) - ok} chưa đủ. Báo cáo: {report}")


if __name__ == "__main__":
    main()
