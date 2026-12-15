import time


def poll(timeout: float, interval: float, fn, what: str = "điều kiện"):
    """Gọi fn() lặp lại đến khi trả về giá trị truthy, rồi trả về giá trị đó.

    Khác pywinauto.timings.wait_until (chờ fn() == True), hàm này dùng được với
    các hàm trả về object như cửa sổ tìm thấy.
    """
    deadline = time.monotonic() + timeout
    while True:
        value = fn()
        if value:
            return value
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Hết {timeout}s mà không thấy {what}")
        time.sleep(interval)
