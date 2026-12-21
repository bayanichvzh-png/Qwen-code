# evraz_theme.py
# Расположение: C:\my_python\evraz_theme.py
# Общая тема EVRAZ / EVRAZ Эволюция для всех проектов в C:\my_python

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Optional

_log = logging.getLogger(__name__)

# ----------------------------------------------------------------------
# 0. АВТООПРЕДЕЛЕНИЕ КОРНЯ C:\my_python
# ----------------------------------------------------------------------
def _find_root() -> Path:
    r"""
   
    Ищет корень репозитория C:\my_python.
    Работает и когда тема лежит в корне, и когда её импортируют
    из подпроекта (Evraz_TZ, KGOK, tabel, ...).
    """
    here = Path(__file__).resolve().parent
    # Если рядом лежит assets — это корень
    for candidate in [here, *here.parents]:
        if (candidate / "assets").is_dir():
            return candidate
    return here


ROOT_DIR = _find_root()
ASSETS_DIR = ROOT_DIR / "assets"
BACKGROUNDS_DIR = ASSETS_DIR / "фоны"
FONTS_DIR = ASSETS_DIR / "fonts"

# ----------------------------------------------------------------------
# 1. ЦВЕТА
# ----------------------------------------------------------------------
EVRAZ_YELLOW = "#FAB82E"
EVRAZ_ORANGE = "#ED7817"
EVRAZ_RED    = "#E32112"
EVRAZ_BLACK  = "#000000"
EVRAZ_WHITE  = "#FFFFFF"

EVRAZ_GRAY_100 = "#F5F5F5"
EVRAZ_GRAY_200 = "#E0E0E0"
EVRAZ_GRAY_400 = "#9E9E9E"
EVRAZ_GRAY_600 = "#616161"
EVRAZ_GRAY_800 = "#212121"

# ----------------------------------------------------------------------
# 2. ШРИФТЫ
# ----------------------------------------------------------------------
FONT_FAMILY   = "GT Eesti Pro Text"
FONT_FALLBACK = "Arial"

FONT_SIZE_SMALL  = 9
FONT_SIZE_NORMAL = 11
FONT_SIZE_LARGE  = 14
FONT_SIZE_HEADER = 18
FONT_SIZE_TITLE  = 24

# ----------------------------------------------------------------------
# 3. ЛОГОТИПЫ (приоритет — ЕВРАЗ | Эволюция)
# ----------------------------------------------------------------------
LOGO_EVRAZ_EVOLUTION      = str(ASSETS_DIR / "ЕВРАЗ Эволюция.png")
LOGO_EVRAZ_RUSSIAN        = str(ASSETS_DIR / "EVRAZ_Logo_Russian_Positive_RGB.png")

# ----------------------------------------------------------------------
# 4. БРЕНД-АРТ
# ----------------------------------------------------------------------
BRAND_ART_ORDER  = ("yellow", "orange", "red")
BRAND_ART_COLORS = {
    "yellow": EVRAZ_YELLOW,
    "orange": EVRAZ_ORANGE,
    "red":    EVRAZ_RED,
}

# ----------------------------------------------------------------------
# 5. ФОНЫ
# ----------------------------------------------------------------------
BACKGROUND_RULES = """
Фоны использовать можно, но:
- логотип ЕВРАЗ | Эволюция размещайте только на белой подложке;
- не наносите логотип прямо на фото, градиент или цветной фон;
- для фотофона используйте белую плашку под логотип;
- бренд-арт не накладывайте на фотографии;
- порядок цветов бренд-арта: жёлтый → оранжевый → красный.
"""

def list_backgrounds() -> list[Path]:
    """Возвращает список доступных фонов из assets/фоны."""
    if not BACKGROUNDS_DIR.is_dir():
        return []
    exts = {".png", ".jpg", ".jpeg", ".webp"}
    return sorted(p for p in BACKGROUNDS_DIR.iterdir() if p.suffix.lower() in exts)

def get_background(name: str) -> Optional[Path]:
    """Возвращает путь к фону по имени файла (без расширения или с ним)."""
    if not BACKGROUNDS_DIR.is_dir():
        return None
    for p in BACKGROUNDS_DIR.iterdir():
        if p.stem.lower() == name.lower() or p.name.lower() == name.lower():
            return p
    return None

# ----------------------------------------------------------------------
# 6. TKINTER / TTK
# ----------------------------------------------------------------------
def apply_tk_theme(root, style=None, base_font: str = FONT_FALLBACK):
    import tkinter as tk
    from tkinter import ttk

    root.configure(bg=EVRAZ_WHITE)
    if style is None:
        style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    style.configure(".", background=EVRAZ_WHITE, foreground=EVRAZ_BLACK,
                    font=(base_font, FONT_SIZE_NORMAL))
    style.configure("TFrame",  background=EVRAZ_WHITE)
    style.configure("TLabel",  background=EVRAZ_WHITE, foreground=EVRAZ_BLACK)

    style.configure("TButton", background=EVRAZ_ORANGE, foreground=EVRAZ_WHITE,
                    borderwidth=0, focuscolor=EVRAZ_ORANGE, padding=(12, 6))
    style.map("TButton",
              background=[("active", EVRAZ_RED), ("disabled", EVRAZ_GRAY_200)],
              foreground=[("disabled", EVRAZ_GRAY_600)])

    style.configure("Accent.TButton", background=EVRAZ_RED,    foreground=EVRAZ_WHITE)
    style.configure("Yellow.TButton", background=EVRAZ_YELLOW, foreground=EVRAZ_BLACK)

    style.configure("TEntry", fieldbackground=EVRAZ_WHITE, foreground=EVRAZ_BLACK,
                    bordercolor=EVRAZ_GRAY_400)
    style.configure("TCombobox", fieldbackground=EVRAZ_WHITE, background=EVRAZ_WHITE)

    style.configure("Treeview", background=EVRAZ_WHITE, fieldbackground=EVRAZ_WHITE,
                    foreground=EVRAZ_BLACK)
    style.configure("Treeview.Heading", background=EVRAZ_YELLOW,
                    foreground=EVRAZ_BLACK, font=(base_font, FONT_SIZE_NORMAL, "bold"))

    return style


def _resolve_logo_file(logo_path: Optional[str]) -> Optional[Path]:
    """
    Разрешает путь к логотипу.
    Сначала — точный путь, потом — автопоиск в assets/ по ключевому слову.
    """
    if logo_path is None:
        logo_path = LOGO_EVRAZ_EVOLUTION

    p = Path(logo_path)
    if p.exists():
        return p

    # Автопоиск в assets: сначала по началу имени, затем по «эволюц»
    if ASSETS_DIR.is_dir():
        exts = {".png", ".jpg", ".jpeg", ".webp", ".svg"}
        files = [f for f in ASSETS_DIR.iterdir() if f.suffix.lower() in exts]

        stem = p.stem.lower()
        # 1) точное совпадение по stem
        for f in files:
            if f.stem.lower() == stem:
                return f
        # 2) начало имени
        for f in files:
            if stem and f.stem.lower().startswith(stem[:10]):
                return f
        # 3) содержит «эволюц»
        for f in files:
            if "эволюц" in f.name.lower():
                return f
    return None


def create_logo_label_tk(parent, logo_path: Optional[str] = None,
                         height: int = 48, bg: str = EVRAZ_WHITE):
    """
    Логотип ЕВРАЗ | Эволюция (приоритетный).

    Цепочка загрузки:
      1. PIL/Pillow — точный ресайз с сохранением пропорций.
      2. Нативный tk.PhotoImage — PNG из Tk 8.6+ (ресайз через subsample).
      3. Текстовая заглушка.

    Пропорции сохраняются во всех случаях.
    """
    import tkinter as tk
    from tkinter import ttk

    resolved = _resolve_logo_file(logo_path)
    if resolved is None:
        _log.warning(f"[evraz_theme] Логотип не найден: {logo_path}")
    else:
        _log.info(f"[evraz_theme] Логотип загружен из: {resolved}")

    frame = ttk.Frame(parent)
    frame.configure(style="TFrame")

    photo = None

    # --- 1. PIL ---
    if resolved is not None:
        try:
            from PIL import Image, ImageTk
            img = Image.open(str(resolved))
            w, h = img.size
            if h > 0:
                new_w = max(1, int(w * (height / h)))
                img = img.resize((new_w, height), Image.LANCZOS)
            photo = ImageTk.PhotoImage(img)
            _log.debug(f"[evraz_theme] Логотип: PIL, {img.size[0]}x{img.size[1]}")
        except Exception as e:
            _log.warning(f"[evraz_theme] PIL недоступен или ошибка: {e}")

    # --- 2. Нативный tk.PhotoImage ---
    if photo is None and resolved is not None:
        try:
            photo = tk.PhotoImage(file=str(resolved))
            h_native = photo.height()
            if h_native > height > 0:
                factor = max(1, round(h_native / height))
                photo = photo.subsample(factor, factor)
            _log.debug(f"[evraz_theme] Логотип: tk.PhotoImage, factor={factor if h_native > height else 1}")
        except Exception as e:
            _log.warning(f"[evraz_theme] tk.PhotoImage ошибка: {e}")
            photo = None

    # --- 3. Отрисовка ---
    if photo is not None:
        lbl = ttk.Label(frame, image=photo)
        lbl.image = photo  # удерживаем ссылку, иначе GC удалит изображение
        lbl.pack()
    else:
        lbl = ttk.Label(frame, text="ЕВРАЗ | Эволюция",
                        font=(FONT_FALLBACK, FONT_SIZE_LARGE, "bold"),
                        foreground=EVRAZ_BLACK, background=bg)
        lbl.pack()
    return frame


def create_logo_on_white_plate_tk(parent, bg_path: Optional[str] = None,
                                  logo_path: Optional[str] = None,
                                  height: int = 48, pad: int = 12):
    """
    Логотип на белой плашке — для использования поверх фото/фона.
    Возвращает ttk.Frame с белым фоном, логотипом и внутренними отступами.
    """
    import tkinter as tk
    from tkinter import ttk

    plate = tk.Frame(parent, bg=EVRAZ_WHITE, padx=pad, pady=pad)
    logo = create_logo_label_tk(plate, logo_path=logo_path, height=height, bg=EVRAZ_WHITE)
    logo.pack()
    return plate


def brand_art_blocks_tk(parent, orientation: str = "vertical", size: int = 20):
    """Три фирменных блока в правильном порядке: жёлтый → оранжевый → красный."""
    import tkinter as tk
    from tkinter import ttk

    frame = ttk.Frame(parent)
    for color in (EVRAZ_YELLOW, EVRAZ_ORANGE, EVRAZ_RED):
        block = tk.Frame(frame, bg=color, width=size, height=size)
        if orientation == "vertical":
            block.pack(side="top", pady=1)
        else:
            block.pack(side="left", padx=1)
    return frame


# ----------------------------------------------------------------------
# 7. QT (PyQt5/6, PySide2/6)
# ----------------------------------------------------------------------
def get_qt_stylesheet() -> str:
    return f"""
    QWidget {{
        background-color: {EVRAZ_WHITE};
        color: {EVRAZ_BLACK};
        font-family: "{FONT_FALLBACK}";
        font-size: {FONT_SIZE_NORMAL}pt;
    }}
    QMainWindow, QDialog {{ background-color: {EVRAZ_WHITE}; }}
    QPushButton {{
        background-color: {EVRAZ_ORANGE};
        color: {EVRAZ_WHITE};
        border: none; padding: 8px 14px; border-radius: 4px;
    }}
    QPushButton:hover   {{ background-color: {EVRAZ_RED}; }}
    QPushButton:disabled {{ background-color: {EVRAZ_GRAY_200};
                            color: {EVRAZ_GRAY_600}; }}
    QPushButton[variant="yellow"] {{
        background-color: {EVRAZ_YELLOW};
        color: {EVRAZ_BLACK};
    }}
    QLineEdit, QTextEdit, QPlainTextEdit, QComboBox {{
        background-color: {EVRAZ_WHITE};
        color: {EVRAZ_BLACK};
        border: 1px solid {EVRAZ_GRAY_400};
        padding: 4px;
    }}
    QLabel {{ background-color: transparent; }}
    QHeaderView::section {{
        background-color: {EVRAZ_YELLOW};
        color: {EVRAZ_BLACK};
        padding: 6px; border: none;
    }}
    QTableView {{
        background-color: {EVRAZ_WHITE};
        alternate-background-color: {EVRAZ_GRAY_100};
        gridline-color: {EVRAZ_GRAY_200};
    }}
    """


# ----------------------------------------------------------------------
# 8. CUSTOMTKINTER
# ----------------------------------------------------------------------
def apply_customtkinter_theme():
    try:
        import customtkinter as ctk
        ctk.set_appearance_mode("light")
    except Exception:
        pass


# ----------------------------------------------------------------------
# 9. BOOTSTRAP ДЛЯ ПОДПРОЕКТОВ
# ----------------------------------------------------------------------
def bootstrap():
    """
    Вызывать в начале main.py любого подпроекта (Evraz_TZ, KGOK, tabel, ...),
    чтобы гарантировать импорт темы из корня C:\\my_python.
    """
    root = _find_root()
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    return root