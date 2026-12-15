"""In cây control của form đăng nhập Bravo10 (mở app nếu chưa có) để tìm selector.

    .venv\\Scripts\\python -X utf8 inspect_login.py [file_ra.txt]
"""
import sys

from bravo_login import launch_and_get_login_window

win = launch_and_get_login_window()
win.print_control_identifiers(filename=sys.argv[1] if len(sys.argv) > 1 else None)
