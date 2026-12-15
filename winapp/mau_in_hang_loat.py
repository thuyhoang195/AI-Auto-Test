"""Chạy hàng loạt: đọc danh sách chứng từ từ Excel, với mỗi dòng:
mở chứng từ (gõ giá trị cột A ở ô tìm kiếm menu) -> F7 -> chụp từng tab mẫu in.

Mặc định đọc Sheet thứ 3 trong D:\\Anh_Test_Render\\Groupincolumn.xlsx:
  - cột A: giá trị gõ vào ô tìm kiếm (tên chứng từ, vd "Phiếu thu tiền mặt");
  - cột B: mã chứng từ (vd "PT"), không bắt buộc: dùng để nhận đúng cửa sổ và đặt
    tên thư mục ảnh. Bỏ bằng --code-col "" (khi đó lấy mã từ cửa sổ mở ra).

Cách dùng:
    .venv\\Scripts\\python -X utf8 mau_in_hang_loat.py
    .venv\\Scripts\\python -X utf8 mau_in_hang_loat.py --start 1 --limit 3     # chạy thử 3 mã đầu
    .venv\\Scripts\\python -X utf8 mau_in_hang_loat.py --pid 18388 --out D:\\Anh_Test_Render

Kết quả: <out>\\Run_<yyyyMMdd_HHmmss>\\<STT>_<mã>\\NN_<tab>.png và ket_qua.csv tổng hợp.
"""
from __future__ import annotations

import argparse
import csv
import time
import traceback
from datetime import datetime
from pathlib import Path

import openpyxl
from PIL import ImageGrab
from pywinauto import Desktop
from pywinauto.keyboard import send_keys

from bravo_login import login
from print_preview_phieu_thu import (
    OPEN_TIMEOUT,
    bravo_windows,
    capture_all_tabs,
    find_main_window,
    go_back,
    open_print_preview,
    open_voucher_by_code,
    slug,
)
from waiting import poll

DEFAULT_EXCEL = r"D:\Anh_Test_Render\Groupincolumn.xlsx"


def col_index(letter: str) -> int:
    """'A' -> 0, 'B' -> 1, ..."""
    n = 0
    for ch in letter.strip().upper():
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def read_items(excel: str, sheet: str, value_col: str, code_col: str | None):
    wb = openpyxl.load_workbook(excel, read_only=True, data_only=True)
    ws = wb.worksheets[int(sheet) - 1] if sheet.isdigit() else wb[sheet]
    vi = col_index(value_col)
    ci = col_index(code_col) if code_col else None
    items = []
    for row_no, row in enumerate(ws.iter_rows(values_only=True), 1):
        value = row[vi] if len(row) > vi else None
        if value is None or str(value).strip() == "":
            continue
        code = row[ci] if ci is not None and len(row) > ci else None
        # Giữ nguyên giá trị ô Excel, không cắt khoảng trắng.
        items.append({"row": row_no, "value": str(value),
                      "code": str(code).strip() if code else ""})
    wb.close()
    print(f"Đọc {len(items)} dòng từ {excel} / sheet {ws.title} / cột {value_col}")
    return items


def item_folder(n: int, item: dict, voucher_id: str = "") -> str:
    """Tên thư mục ảnh: ưu tiên mã cột B, rồi mã của cửa sổ chứng từ, cuối cùng là giá trị cột A."""
    return f"{n:03d}_{slug(item['code'] or voucher_id or item['value'])}"


def close_new_windows(pid: int, baseline: set[int]):
    """Đóng mọi cửa sổ Bravo mở ra trong lúc xử lý một mã (mẫu in, chứng từ, hộp thoại...)."""
    desk = Desktop(backend="uia")
    for _ in range(3):  # đóng chứng từ có thể bật thêm hộp thoại -> lặp vài lần
        new = [w for w in bravo_windows(pid) if w.handle not in baseline]
        if not new:
            return
        for w in reversed(new):
            try:
                desk.window(handle=w.handle).close()
            except Exception:
                pass
            time.sleep(0.8)
    send_keys("{ESC}")


def process_one(main, item: dict, run_dir: Path, n: int,
                open_timeout: int) -> tuple[str, int, str, Path]:
    """Trả về (trạng thái, số ảnh, ghi chú, thư mục ảnh)."""
    voucher = open_voucher_by_code(main, item["value"], timeout=open_timeout,
                                   voucher_code=item["code"] or None)
    title = voucher.window_text()
    if title.strip() != item["value"].strip():
        print(f"  Lưu ý: tiêu đề '{title}' khác giá trị trong Excel '{item['value']}'")
    voucher_id = voucher.element_info.automation_id
    out_dir = run_dir / item_folder(n, item, voucher_id)
    preview = open_print_preview(voucher, timeout=open_timeout)   # F7 + Maximize
    saved = capture_all_tabs(preview, out_dir)
    go_back(preview)                                               # nút "Quay lại"
    return "OK", len(saved), f"{title} ({voucher_id})", out_dir


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--excel", default=DEFAULT_EXCEL)
    ap.add_argument("--sheet", default="3", help="số thứ tự (1, 2, 3...) hoặc tên sheet")
    ap.add_argument("--col", default="A", help="cột chứa giá trị gõ vào ô tìm kiếm (tên chứng từ)")
    ap.add_argument("--code-col", default="B",
                    help="cột chứa mã chứng từ (nhận cửa sổ, đặt tên thư mục), '' để bỏ")
    ap.add_argument("--start", type=int, default=1, help="bắt đầu từ mã thứ mấy (tính từ 1)")
    ap.add_argument("--limit", type=int, default=0, help="chỉ chạy N mã (0 = tất cả)")
    ap.add_argument("--out", default=r"D:\Anh_Test_Render")
    ap.add_argument("--pid", type=int, help="chỉ dùng phiên Bravo có process id này")
    ap.add_argument("--timeout", type=int, default=OPEN_TIMEOUT,
                    help="giây chờ mở chứng từ / mẫu in cho mỗi mã")
    args = ap.parse_args()

    items = read_items(args.excel, args.sheet, args.col, args.code_col or None)
    items = items[args.start - 1:]
    if args.limit:
        items = items[:args.limit]

    main_win = find_main_window(args.pid)
    if main_win is None:
        print("Chưa có phiên Bravo đã đăng nhập -> đăng nhập")
        login()
        main_win = poll(OPEN_TIMEOUT, 1, find_main_window, "phiên Bravo đã đăng nhập")
    pid = main_win.wrapper_object().element_info.process_id
    print(f"Dùng phiên Bravo pid={pid}")

    run_dir = Path(args.out) / f"Run_{datetime.now():%Y%m%d_%H%M%S}"
    run_dir.mkdir(parents=True, exist_ok=True)
    report = run_dir / "ket_qua.csv"
    rows = []

    for n, item in enumerate(items, args.start):
        label = f"[{n}/{args.start + len(items) - 1}] {item['value']}" + (f" ({item['code']})" if item["code"] else "")
        print(f"\n{label}")
        item_dir = run_dir / item_folder(n, item)
        baseline = {w.handle for w in bravo_windows(pid)}
        t0 = time.time()
        try:
            status, shots, note, item_dir = process_one(main_win, item, run_dir, n, args.timeout)
        except Exception as e:
            status, shots, note = "LOI", 0, f"{type(e).__name__}: {e}"
            print(f"  LỖI: {note}")
            item_dir.mkdir(parents=True, exist_ok=True)
            ImageGrab.grab().save(item_dir / "loi_man_hinh.png")
            (item_dir / "loi.txt").write_text(traceback.format_exc(), encoding="utf-8")
        finally:
            close_new_windows(pid, baseline)

        rows.append({"stt": n, "dong_excel": item["row"], "gia_tri_tim": item["value"], "ma": item["code"],
                     "trang_thai": status, "so_anh": shots, "giay": round(time.time() - t0, 1),
                     "ghi_chu": note, "thu_muc": str(item_dir)})
        # Ghi báo cáo sau mỗi mã: dừng giữa chừng vẫn còn kết quả.
        with report.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    ok = sum(r["trang_thai"] == "OK" for r in rows)
    print(f"\nXong {len(rows)} mã: {ok} OK, {len(rows) - ok} lỗi. Báo cáo: {report}")


if __name__ == "__main__":
    main()
