"""TopaLent — дизайн и печать траурных лент (магазин «Память»)."""
import json
import os
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import ImageTk

from topalent.printing import PrintError, default_printer, list_printers, print_ribbon
from topalent.render import (DESIGNS, EMPTY_EMBLEM, INK_COLORS, NO_EMBLEM, RIBBON_COLORS, Ribbon,
                             colorize, list_clipart, render)

APP = "TopaLent"
SETTINGS = os.path.join(os.path.expanduser("~"), ".topalent.json")

PHRASES_LEFT = [
    # классика
    "ВЕЧНАЯ ПАМЯТЬ", "СКОРБИМ", "ПОМНИМ, ЛЮБИМ, СКОРБИМ", "С ГЛУБОКОЙ СКОРБЬЮ",
    "СВЕТЛАЯ ПАМЯТЬ", "ПОКОЙСЯ С МИРОМ", "ЦАРСТВИЕ НЕБЕСНОЕ", "ЗЕМЛЯ ТЕБЕ ПУХОМ",
    "В НАШИХ СЕРДЦАХ НАВСЕГДА", "СКОРБИМ И БУДЕМ ПОМНИТЬ", "С ТОСКОЙ В СЕРДЦЕ",
    "С ЛЮБОВЬЮ И БЛАГОДАРНОСТЬЮ ЗА ВСЁ", "С ГОРЕЧЬЮ ПРОВОЖАЕМ ТЕБЯ",
    # родным
    "ДОРОГОМУ МУЖУ", "ДОРОГОМУ МУЖУ И ОТЦУ", "ЛЮБИМОЙ ЖЕНЕ", "ДОРОГОЙ ЖЕНЕ И МАМЕ",
    "ЛЮБИМОЙ МАМЕ", "ЛЮБИМОЙ МАМЕ И БАБУШКЕ", "ДОРОГОМУ ПАПЕ", "ДОРОГОМУ ПАПЕ И ДЕДУШКЕ",
    "ДОРОГОЙ БАБУШКЕ", "ДОРОГОМУ ДЕДУШКЕ", "ДОРОГОЙ БАБУШКЕ И ПРАБАБУШКЕ",
    "ДОРОГОМУ ДЕДУШКЕ И ПРАДЕДУШКЕ", "ДОРОГОМУ СЫНУ", "ДОРОГОЙ ДОЧЕРИ",
    "ДОРОГОМУ БРАТУ", "ДОРОГОЙ СЕСТРЕ", "ДОРОГОМУ ДРУГУ", "ДОРОГОМУ КОЛЛЕГЕ",
    # военным
    "ГЕРОЮ", "ВЕЧНАЯ СЛАВА ГЕРОЮ", "ТОМУ, КТО СТОЯЛ НА СТРАЖЕ ОТЕЧЕСТВА",
    "ПОМНИМ. ГОРДИМСЯ. СКОРБИМ",
]
PHRASES_RIGHT = [
    "ОТ РОДНЫХ И БЛИЗКИХ", "ОТ ЛЮБЯЩЕЙ И СКОРБЯЩЕЙ СЕМЬИ", "ОТ ЖЕНЫ И ДЕТЕЙ",
    "ОТ МУЖА И ДЕТЕЙ", "ОТ ЖЕНЫ", "ОТ МУЖА", "ОТ ДЕТЕЙ И ВНУКОВ", "ОТ ЛЮБЯЩИХ ДЕТЕЙ И ВНУКОВ",
    "ОТ ВНУКОВ", "ОТ ВНУКОВ И ПРАВНУКОВ", "ОТ СЫНА", "ОТ ДОЧЕРИ", "ОТ РОДИТЕЛЕЙ",
    "ОТ БРАТА", "ОТ СЕСТРЫ", "ОТ ДРУЗЕЙ", "ОТ ДРУЗЕЙ И КОЛЛЕГ", "ОТ КОЛЛЕКТИВА",
    "ОТ КОЛЛЕГ ПО РАБОТЕ", "ОТ СОСЕДЕЙ", "ОТ ОДНОКЛАССНИКОВ", "ОТ СОСЛУЖИВЦЕВ",
    "ОТ СЕМЬИ ", "ПОМНИМ, ЛЮБИМ, СКОРБИМ", "ВЕЧНАЯ ПАМЯТЬ",
]

DEFAULTS = {
    "length_mm": 2000, "width_mm": 100, "design": "Венок с крестом",
    "ribbon": "Белая", "ink": "Чёрный", "printer": "", "method": "driver",
    "flip": False, "upper": True, "density": 10, "speed": 3,
    "emblem": NO_EMBLEM, "mirror": True,
}


def load_settings():
    s = dict(DEFAULTS)
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            s.update(json.load(f))
    except Exception:
        pass
    return s


class App(tk.Tk):
    PREVIEW_DPI = 22  # превью быстро, печать — в полном разрешении

    def __init__(self):
        super().__init__()
        self.title(f"{APP} — траурные ленты")
        self.geometry("1400x680")
        self.minsize(1000, 560)
        self.s = load_settings()
        self._job = None
        self._photo = None

        style = ttk.Style(self)
        try:
            style.theme_use("vista" if sys.platform.startswith("win") else "clam")
        except tk.TclError:
            pass
        style.configure("Big.TButton", font=("Segoe UI", 12, "bold"), padding=8)
        style.configure("H.TLabel", font=("Segoe UI", 10, "bold"))

        self._build()
        self._refresh_preview()

    # ------------------------------------------------------------ интерфейс --
    def _build(self):
        root = ttk.Frame(self, padding=12)
        root.pack(fill="both", expand=True)

        # --- тексты
        txt = ttk.LabelFrame(root, text=" Надпись ", padding=10)
        txt.pack(fill="x")
        self.left = tk.StringVar(value="ВЕЧНАЯ ПАМЯТЬ")
        self.right = tk.StringVar(value="ОТ РОДНЫХ И БЛИЗКИХ")
        for row, (label, var, phrases) in enumerate((
                ("Левая половина:", self.left, PHRASES_LEFT),
                ("Правая половина:", self.right, PHRASES_RIGHT))):
            ttk.Label(txt, text=label, style="H.TLabel").grid(row=row, column=0, sticky="w", pady=4)
            cb = ttk.Combobox(txt, textvariable=var, values=phrases, font=("Segoe UI", 14))
            cb.grid(row=row, column=1, sticky="ew", padx=8, pady=4)
            var.trace_add("write", lambda *_: self._schedule())
        txt.columnconfigure(1, weight=1)
        self.upper = tk.BooleanVar(value=self.s["upper"])
        ttk.Checkbutton(txt, text="ЗАГЛАВНЫМИ", variable=self.upper,
                        command=self._schedule).grid(row=0, column=2, padx=6)
        ttk.Button(txt, text="⇄ поменять", command=self._swap).grid(row=1, column=2, padx=6)

        # --- оформление
        mid = ttk.Frame(root)
        mid.pack(fill="x", pady=(10, 0))

        des = ttk.LabelFrame(mid, text=" Дизайн ", padding=10)
        des.pack(side="left", fill="y")
        self.design = tk.StringVar(value=self.s["design"] if self.s["design"] in DESIGNS else next(iter(DESIGNS)))
        for name in DESIGNS:
            ttk.Radiobutton(des, text=name, value=name, variable=self.design,
                            command=self._schedule).pack(anchor="w", pady=1)

        emb = ttk.LabelFrame(mid, text=" Картинка по краям ", padding=10)
        emb.pack(side="left", fill="y", padx=(10, 0))
        clips = list_clipart()
        self.emblem_values = [NO_EMBLEM, EMPTY_EMBLEM] + [f"{c}/{n}" for c, ns in clips.items() for n in ns]
        self.emblem = tk.StringVar(value=self.s["emblem"] if self.s["emblem"] in self.emblem_values else NO_EMBLEM)
        ttk.Combobox(emb, textvariable=self.emblem, values=self.emblem_values, state="readonly",
                     width=30, height=25).pack(anchor="w")
        self.mirror = tk.BooleanVar(value=self.s["mirror"])
        ttk.Checkbutton(emb, text="Справа зеркально", variable=self.mirror,
                        command=self._schedule).pack(anchor="w", pady=(6, 0))
        ttk.Label(emb, text="Свои картинки: папка «Картинки»\nрядом с программой", foreground="#666").pack(anchor="w", pady=(8, 0))
        self.emblem.trace_add("write", lambda *_: self._schedule())

        col = ttk.LabelFrame(mid, text=" Лента и краска ", padding=10)
        col.pack(side="left", fill="y", padx=10)
        self.ribbon = tk.StringVar(value=self.s["ribbon"])
        self.ink = tk.StringVar(value=self.s["ink"])
        ttk.Label(col, text="Цвет ленты:").grid(row=0, column=0, sticky="w")
        ttk.Combobox(col, textvariable=self.ribbon, values=list(RIBBON_COLORS), state="readonly",
                     width=12).grid(row=0, column=1, pady=3)
        ttk.Label(col, text="Риббон (краска):").grid(row=1, column=0, sticky="w")
        ttk.Combobox(col, textvariable=self.ink, values=list(INK_COLORS), state="readonly",
                     width=12).grid(row=1, column=1, pady=3)
        ttk.Label(col, text="Длина, мм:").grid(row=2, column=0, sticky="w")
        self.length = tk.StringVar(value=str(self.s["length_mm"]))
        ttk.Spinbox(col, from_=300, to=2200, increment=50, textvariable=self.length,
                    width=10).grid(row=2, column=1, pady=3)
        ttk.Label(col, text="Ширина, мм:").grid(row=3, column=0, sticky="w")
        self.width = tk.StringVar(value=str(self.s["width_mm"]))
        ttk.Spinbox(col, from_=40, to=104, increment=5, textvariable=self.width,
                    width=10).grid(row=3, column=1, pady=3)
        for v in (self.ribbon, self.ink, self.length, self.width):
            v.trace_add("write", lambda *_: self._schedule())

        pr = ttk.LabelFrame(mid, text=" Печать ", padding=10)
        pr.pack(side="left", fill="both", expand=True)
        printers = list_printers()
        self.printer = tk.StringVar(value=self.s["printer"] if self.s["printer"] in printers else default_printer())
        ttk.Label(pr, text="Принтер:").grid(row=0, column=0, sticky="w")
        ttk.Combobox(pr, textvariable=self.printer, values=printers, state="readonly",
                     width=30).grid(row=0, column=1, columnspan=2, sticky="ew", pady=3)
        ttk.Label(pr, text="Копий:").grid(row=1, column=0, sticky="w")
        self.copies = tk.IntVar(value=1)
        ttk.Spinbox(pr, from_=1, to=50, textvariable=self.copies, width=6).grid(row=1, column=1, sticky="w")
        self.method = tk.StringVar(value=self.s["method"])
        ttk.Label(pr, text="Способ:").grid(row=2, column=0, sticky="w")
        m = ttk.Frame(pr)
        m.grid(row=2, column=1, columnspan=2, sticky="w")
        ttk.Radiobutton(m, text="Через драйвер", value="driver", variable=self.method).pack(side="left")
        ttk.Radiobutton(m, text="Напрямую (TSPL)", value="tspl", variable=self.method).pack(side="left", padx=8)
        self.flip = tk.BooleanVar(value=self.s["flip"])
        ttk.Checkbutton(pr, text="Перевернуть на 180°", variable=self.flip).grid(row=3, column=1, sticky="w")
        btns = ttk.Frame(pr)
        btns.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(8, 0))
        self.print_btn = ttk.Button(btns, text="🖨  ПЕЧАТЬ", style="Big.TButton", command=self._print)
        self.print_btn.pack(side="left", fill="x", expand=True)
        ttk.Button(btns, text="Сохранить PDF", command=lambda: self._save("pdf")).pack(side="left", padx=6)
        ttk.Button(btns, text="PNG", command=lambda: self._save("png")).pack(side="left")
        pr.columnconfigure(1, weight=1)

        # --- превью
        pv = ttk.LabelFrame(root, text=" Как будет выглядеть (две половины ленты) ", padding=8)
        pv.pack(fill="both", expand=True, pady=(10, 0))
        self.canvas = tk.Canvas(pv, bg="#7a7a7a", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self._schedule())

        self.status = tk.StringVar(value="Готово")
        ttk.Label(root, textvariable=self.status, foreground="#555").pack(anchor="w", pady=(6, 0))

    # ---------------------------------------------------------------- логика --
    def _swap(self):
        a, b = self.left.get(), self.right.get()
        self.left.set(b)
        self.right.set(a)

    def _num(self, var, default, lo, hi):
        try:
            return max(lo, min(hi, float(var.get().replace(",", "."))))
        except Exception:
            return default

    def ribbon_spec(self, dpi=203):
        l, r = self.left.get().strip(), self.right.get().strip()
        if self.upper.get():
            l, r = l.upper(), r.upper()
        return Ribbon(l, r, self._num(self.length, 2000, 300, 2200),
                      self._num(self.width, 100, 40, 104), dpi,
                      emblem=self.emblem.get(), mirror=self.mirror.get())

    def _schedule(self):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(120, self._refresh_preview)

    def _refresh_preview(self):
        self._job = None
        cw, ch = max(200, self.canvas.winfo_width()), max(100, self.canvas.winfo_height())
        rb = self.ribbon_spec(self.PREVIEW_DPI * 2)
        try:
            img = colorize(render(self.design.get(), rb), self.ribbon.get(), self.ink.get())
        except Exception as e:
            self.status.set(f"Ошибка превью: {e}")
            return
        W, H = img.size
        halves = [img.crop((0, 0, W // 2, H)), img.crop((W // 2, 0, W, H))]
        pad = 14
        tw = cw - 2 * pad
        th = int(H * tw / (W // 2))
        if 2 * th + 3 * pad > ch:
            th = (ch - 3 * pad) // 2
            tw = int((W // 2) * th / H)
        from PIL import Image
        sheet = Image.new("RGB", (cw, ch), (122, 122, 122))
        x0 = (cw - tw) // 2
        for i, part in enumerate(halves):
            sheet.paste(part.resize((tw, th), Image.LANCZOS), (x0, pad + i * (th + pad)))
        self._photo = ImageTk.PhotoImage(sheet)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, image=self._photo, anchor="nw")
        self.status.set(f"Лента {rb.length_mm:g} × {rb.width_mm:g} мм · дизайн «{self.design.get()}»")

    def _save_settings(self):
        self.s.update({
            "design": self.design.get(), "ribbon": self.ribbon.get(), "ink": self.ink.get(),
            "printer": self.printer.get(), "method": self.method.get(), "flip": self.flip.get(),
            "upper": self.upper.get(), "emblem": self.emblem.get(), "mirror": self.mirror.get(),
            "length_mm": self._num(self.length, 2000, 300, 2200),
            "width_mm": self._num(self.width, 100, 40, 104),
        })
        try:
            with open(SETTINGS, "w", encoding="utf-8") as f:
                json.dump(self.s, f, ensure_ascii=False, indent=1)
        except Exception:
            pass

    def _print(self):
        rb = self.ribbon_spec()
        if not (rb.left or rb.right):
            messagebox.showwarning(APP, "Введите текст ленты")
            return
        self._save_settings()
        args = (self.method.get(), self.printer.get(), self.design.get(), rb,
                max(1, int(self.copies.get() or 1)), self.flip.get(),
                self.s.get("density", 10), self.s.get("speed", 3))
        self.print_btn.state(["disabled"])
        self.status.set("Отправляю на печать…")

        def work():
            try:
                print_ribbon(*args)
                msg = None
            except PrintError as e:
                msg = str(e)
            except Exception as e:  # ошибки драйвера Windows
                msg = f"{type(e).__name__}: {e}"
            self.after(0, lambda: self._printed(msg))

        threading.Thread(target=work, daemon=True).start()

    def _printed(self, err):
        self.print_btn.state(["!disabled"])
        if err:
            self.status.set("Ошибка печати")
            hint = ("\n\nПопробуйте способ «Напрямую (TSPL)»." if self.method.get() == "driver"
                    else "\n\nПопробуйте способ «Через драйвер».")
            messagebox.showerror(APP, f"Не удалось напечатать:\n{err}{hint}")
        else:
            self.status.set(f"Отправлено на «{self.printer.get()}» ✓")

    def _save(self, kind):
        self._save_settings()
        rb = self.ribbon_spec()
        name = (rb.left or "лента")[:30].strip().replace(" ", "_")
        path = filedialog.asksaveasfilename(
            defaultextension="." + kind, initialfile=f"{name}.{kind}",
            filetypes=[("PDF", "*.pdf")] if kind == "pdf" else [("PNG", "*.png")])
        if not path:
            return
        img = colorize(render(self.design.get(), rb), self.ribbon.get(), self.ink.get())
        if kind == "pdf":
            img.save(path, resolution=rb.dpi)
        else:
            img.save(path, dpi=(rb.dpi, rb.dpi))
        self.status.set(f"Сохранено: {path}")

    def destroy(self):
        self._save_settings()
        super().destroy()


if __name__ == "__main__":
    App().mainloop()
