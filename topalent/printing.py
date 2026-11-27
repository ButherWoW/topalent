"""Печать ленты на TSC TE200 (и другие TSPL-принтеры) под Windows.

Два способа:
  * "driver" — через драйвер Windows (как BarTender). Размер бумаги
    задаётся программой (100 × 2000 мм), картинка поворачивается под
    направление подачи автоматически.
  * "tspl"   — напрямую командами принтера (RAW TSPL). Не зависит от
    настроек драйвера — запасной вариант, если драйвер режет ленту.
"""
import sys

from PIL import Image, ImageWin

from .render import Ribbon, render, to_print_bitmap

IS_WINDOWS = sys.platform.startswith("win")
if IS_WINDOWS:
    import win32con
    import win32gui
    import win32print
    import win32ui


class PrintError(Exception):
    pass


def list_printers():
    if not IS_WINDOWS:
        return []
    flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
    return [p[2] for p in win32print.EnumPrinters(flags)]


def default_printer():
    names = list_printers()
    for n in names:
        if "TE200" in n.upper() and "ЛЕНТ" in n.upper():
            return n
    for n in names:
        if "TSC" in n.upper():
            return n
    if IS_WINDOWS:
        try:
            return win32print.GetDefaultPrinter()
        except Exception:
            pass
    return names[0] if names else ""


def _bitmap_for_feed(design, rb: Ribbon, dpi, flip=False):
    """Лента ориентирована вдоль подачи: ширина = поперёк головки."""
    mask = render(design, Ribbon(rb.left, rb.right, rb.length_mm, rb.width_mm, dpi, rb.emblem, rb.mirror))
    # длинная сторона идёт вдоль подачи бумаги -> поворот на 90°
    mask = mask.rotate(-90 if not flip else 90, expand=True)
    return mask


# ---------------------------------------------------------------- драйвер ----
def print_driver(printer, design, rb: Ribbon, copies=1, flip=False):
    if not IS_WINDOWS:
        raise PrintError("Печать работает только в Windows")
    h = win32print.OpenPrinter(printer)
    try:
        devmode = win32print.GetPrinter(h, 2)["pDevMode"]
        if devmode is None:
            raise PrintError("Драйвер принтера не отдал настройки (DEVMODE)")
        # размер бумаги в десятых долях миллиметра; ширина поперёк головки
        devmode.PaperSize = 256  # DMPAPER_USER (произвольный)
        devmode.PaperWidth = int(round(rb.width_mm * 10))
        devmode.PaperLength = int(round(rb.length_mm * 10))
        devmode.Orientation = win32con.DMORIENT_PORTRAIT
        devmode.Copies = 1
        devmode.Fields |= (win32con.DM_PAPERSIZE | win32con.DM_PAPERWIDTH |
                           win32con.DM_PAPERLENGTH | win32con.DM_ORIENTATION)
        # важно: дать драйверу «впитать» размер в свою приватную часть настроек,
        # иначе драйвер TSC печатает по старому размеру этикетки (обрезает ленту)
        try:
            win32print.DocumentProperties(0, h, printer, devmode, devmode,
                                          win32con.DM_IN_BUFFER | win32con.DM_OUT_BUFFER)
        except Exception:
            pass
    finally:
        win32print.ClosePrinter(h)

    hdc_raw = win32gui.CreateDC("WINSPOOL", printer, devmode)
    dc = win32ui.CreateDCFromHandle(hdc_raw)
    try:
        dpi_x = dc.GetDeviceCaps(win32con.LOGPIXELSX)
        pw = dc.GetDeviceCaps(win32con.PHYSICALWIDTH)
        ph = dc.GetDeviceCaps(win32con.PHYSICALHEIGHT)
        offx = dc.GetDeviceCaps(win32con.PHYSICALOFFSETX)
        offy = dc.GetDeviceCaps(win32con.PHYSICALOFFSETY)

        dpi_y = dc.GetDeviceCaps(win32con.LOGPIXELSY)
        got_w = pw / dpi_x * 25.4
        got_l = ph / dpi_y * 25.4
        long_side, short_side = max(got_w, got_l), min(got_w, got_l)
        if long_side < rb.length_mm * 0.9:
            raise PrintError(
                f"Драйвер дал лист {short_side:.0f} × {long_side:.0f} мм вместо "
                f"{rb.width_mm:g} × {rb.length_mm:g} мм — лента обрежется.\n"
                "Выберите способ «Напрямую (TSPL)» или задайте размер "
                f"{rb.width_mm:g} × {rb.length_mm:g} мм в «Настройках печати» драйвера.")

        img = _bitmap_for_feed(design, rb, dpi_x, flip)
        if (pw > ph) != (img.width > img.height):
            # драйвер всё равно дал альбомную страницу — подстраиваемся
            img = img.rotate(90, expand=True)
        img = img.resize((pw, ph)).convert("RGB")
        dib = ImageWin.Dib(img)

        dc.StartDoc("TopaLent — " + (rb.left + " / " + rb.right)[:60])
        for _ in range(max(1, int(copies))):
            dc.StartPage()
            dib.draw(dc.GetHandleOutput(), (-offx, -offy, pw - offx, ph - offy))
            dc.EndPage()
        dc.EndDoc()
    finally:
        dc.DeleteDC()


# ------------------------------------------------------------------- TSPL ----
def tspl_job(design, rb: Ribbon, copies=1, dpi=203, density=10, speed=3, flip=False):
    """Собрать задание TSPL: SIZE, BITMAP, PRINT."""
    img = to_print_bitmap(_bitmap_for_feed(design, rb, dpi, flip))
    w, h = img.size
    wbytes = (w + 7) // 8
    # TSPL BITMAP: бит 0 = точка печатается, 1 = пусто.
    # В PIL режиме "1": 0 = чёрный (краска) -> совпадает.
    padded = Image.new("1", (wbytes * 8, h), 1)
    padded.paste(img, (0, 0))
    data = padded.tobytes()
    head = (
        f"SIZE {rb.width_mm:g} mm, {rb.length_mm:g} mm\r\n"
        "GAP 0 mm, 0 mm\r\n"
        f"DENSITY {density}\r\n"
        f"SPEED {speed}\r\n"
        "DIRECTION 0\r\n"
        "REFERENCE 0,0\r\n"
        "CLS\r\n"
        f"BITMAP 0,0,{wbytes},{h},0,"
    ).encode("ascii")
    tail = f"\r\nPRINT 1,{max(1, int(copies))}\r\n".encode("ascii")
    return head + data + tail


def print_tspl(printer, design, rb: Ribbon, copies=1, density=10, speed=3, flip=False):
    if not IS_WINDOWS:
        raise PrintError("Печать работает только в Windows")
    job = tspl_job(design, rb, copies, density=density, speed=speed, flip=flip)
    h = win32print.OpenPrinter(printer)
    try:
        win32print.StartDocPrinter(h, 1, ("TopaLent TSPL", None, "RAW"))
        try:
            win32print.StartPagePrinter(h)
            win32print.WritePrinter(h, job)
            win32print.EndPagePrinter(h)
        finally:
            win32print.EndDocPrinter(h)
    finally:
        win32print.ClosePrinter(h)


def print_ribbon(method, printer, design, rb, copies=1, flip=False, density=10, speed=3):
    if not printer:
        raise PrintError("Не выбран принтер")
    if method == "tspl":
        print_tspl(printer, design, rb, copies, density, speed, flip)
    else:
        print_driver(printer, design, rb, copies, flip)
