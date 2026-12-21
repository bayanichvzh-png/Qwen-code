#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
ЕВРАЗ | Эволюция — Унифицированное приложение v4
Три мастера:
  1. Сборка исходных .xls/.xlsx в единый датасет (Excel/CSV/Parquet)
  2. Сборка и обслуживание базы данных SQLite
  3. Работа с БД: конструктор срезов + SQL-редактор

Дополнительно:
  • Универсальные горячие клавиши (Ctrl+C/V/X/A) во всех полях ввода
  • Кастомный календарь EvrazDatePicker в фирменных цветах
  • Реестр загруженных периодов с VACUUM и удалением
  • Шаблоны SQL, кнопка «Схема БД для ИИ», фоновое выполнение с отменой
  • Живой поиск по должностям, запоминание путей в config.json
"""
import os
import re
import sys
import json
import time
import hashlib
import sqlite3
import threading
import subprocess
import importlib.util
from pathlib import Path
from datetime import datetime, date
from typing import Optional, Tuple, Dict, List, Any, Callable
from calendar import monthrange

# ============================================================
# ПОДКЛЮЧЕНИЕ КОРПОРАТИВНОЙ ТЕМЫ EVRAZ
# ============================================================
HERE = Path(__file__).resolve().parent
for candidate in [HERE, *HERE.parents]:
    if (candidate / "evraz_theme.py").is_file() or (candidate / "assets").is_dir():
        if str(candidate) not in sys.path:
            sys.path.insert(0, str(candidate))
        break

try:
    from evraz_theme import (
        bootstrap, apply_tk_theme, create_logo_label_tk, brand_art_blocks_tk,
        EVRAZ_YELLOW, EVRAZ_ORANGE, EVRAZ_RED, EVRAZ_BLACK, EVRAZ_WHITE,
        EVRAZ_GRAY_100, EVRAZ_GRAY_200, EVRAZ_GRAY_400, EVRAZ_GRAY_600, EVRAZ_GRAY_800,
        FONT_FAMILY, FONT_FALLBACK,
        FONT_SIZE_SMALL, FONT_SIZE_NORMAL, FONT_SIZE_LARGE, FONT_SIZE_HEADER,
    )
    bootstrap()
except ImportError:
    EVRAZ_YELLOW = "#FAB82E"; EVRAZ_ORANGE = "#ED7817"; EVRAZ_RED = "#E32112"
    EVRAZ_BLACK = "#000000"; EVRAZ_WHITE = "#FFFFFF"
    EVRAZ_GRAY_100 = "#F5F5F5"; EVRAZ_GRAY_200 = "#E0E0E0"
    EVRAZ_GRAY_400 = "#9E9E9E"; EVRAZ_GRAY_600 = "#616161"; EVRAZ_GRAY_800 = "#212121"
    FONT_FAMILY = "GT Eesti Pro Text"; FONT_FALLBACK = "Arial"
    FONT_SIZE_SMALL = 9; FONT_SIZE_NORMAL = 11
    FONT_SIZE_LARGE = 14; FONT_SIZE_HEADER = 18

    def apply_tk_theme(root, style=None, base_font=FONT_FALLBACK):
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
        style.configure("TFrame", background=EVRAZ_WHITE)
        style.configure("TLabel", background=EVRAZ_WHITE, foreground=EVRAZ_BLACK)
        style.configure("TButton", background=EVRAZ_ORANGE, foreground=EVRAZ_WHITE,
                        borderwidth=0, padding=(12, 6))
        style.map("TButton", background=[("active", EVRAZ_RED), ("disabled", EVRAZ_GRAY_200)])
        return style

    def create_logo_label_tk(parent, logo_path=None, height=42, bg=EVRAZ_WHITE):
        from tkinter import ttk
        return ttk.Label(parent, text="ЕВРАЗ | Эволюция",
                         font=(FONT_FALLBACK, FONT_SIZE_LARGE, "bold"),
                         foreground=EVRAZ_BLACK, background=bg)

    def brand_art_blocks_tk(parent, orientation="horizontal", size=14):
        import tkinter as tk
        from tkinter import ttk
        frame = ttk.Frame(parent)
        for color in (EVRAZ_YELLOW, EVRAZ_ORANGE, EVRAZ_RED):
            b = tk.Frame(frame, bg=color, width=size, height=size)
            if orientation == "vertical":
                b.pack(side="top", pady=1)
            else:
                b.pack(side="left", padx=1)
        return frame

# ============================================================
# АВТОУСТАНОВКА ПАКЕТОВ
# ============================================================
def ensure_package(package_name: str, import_name: str = None) -> bool:
    if import_name is None:
        import_name = package_name
    try:
        importlib.import_module(import_name)
        return True
    except ImportError:
        try:
            subprocess.check_call([sys.executable, '-m', 'pip', 'install', package_name],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except Exception:
            return False

for _pkg in ('xlrd', 'openpyxl', 'pandas'):
    if not ensure_package(_pkg):
        import tkinter as tk
        from tkinter import messagebox
        r = tk.Tk(); r.withdraw()
        messagebox.showerror("Ошибка зависимостей",
                             f"Не удалось установить '{_pkg}'.\nВыполните: pip install {_pkg}")
        sys.exit(1)

import pandas as pd
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext, simpledialog, font as tkfont

# ============================================================
# КОНФИГУРАЦИЯ (запоминание путей)
# ============================================================
CONFIG_PATH = HERE / "evraz_tabel_v4_config.json"

def load_config() -> Dict[str, Any]:
    try:
        if CONFIG_PATH.is_file():
            with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception:
        pass
    return {}

def save_config(cfg: Dict[str, Any]):
    try:
        with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

# ============================================================
# УНИВЕРСАЛЬНЫЕ ГОРЯЧИЕ КЛАВИШИ + КОНТЕКСТНОЕ МЕНЮ
# ============================================================
class UniversalClipboardMixin:
    """
    Миксин для Entry/Text: добавляет Ctrl+C/V/X/A на обеих раскладках
    и контекстное меню по ПКМ.
    """
    def attach_clipboard_bindings(self):
        w = self
        # Латиница
        w.bind("<Control-c>", lambda e: self._uc_copy())
        w.bind("<Control-C>", lambda e: self._uc_copy())
        w.bind("<Control-v>", lambda e: self._uc_paste())
        w.bind("<Control-V>", lambda e: self._uc_paste())
        w.bind("<Control-x>", lambda e: self._uc_cut())
        w.bind("<Control-X>", lambda e: self._uc_cut())
        w.bind("<Control-a>", lambda e: self._uc_select_all())
        w.bind("<Control-A>", lambda e: self._uc_select_all())
        # Кириллица
        w.bind("<Control-Cyrillic_es>", lambda e: self._uc_copy())
        w.bind("<Control-Cyrillic_ES>", lambda e: self._uc_copy())
        w.bind("<Control-Cyrillic_em>", lambda e: self._uc_paste())
        w.bind("<Control-Cyrillic_EM>", lambda e: self._uc_paste())
        w.bind("<Control-Cyrillic_che>", lambda e: self._uc_cut())
        w.bind("<Control-Cyrillic_CHE>", lambda e: self._uc_cut())
        w.bind("<Control-Cyrillic_ef>", lambda e: self._uc_select_all())
        w.bind("<Control-Cyrillic_EF>", lambda e: self._uc_select_all())
        # ПКМ — контекстное меню
        w.bind("<Button-3>", self._uc_show_menu)

    def _uc_get_root(self):
        try:
            return self.winfo_toplevel()
        except Exception:
            return None

    def _uc_copy(self, event=None):
        root = self._uc_get_root()
        try:
            if isinstance(self, tk.Text):
                text = self.get("sel.first", "sel.last")
            else:
                text = self.selection_get()
            if text and root:
                root.clipboard_clear()
                root.clipboard_append(text)
        except tk.TclError:
            pass
        return "break"

    def _uc_paste(self, event=None):
        root = self._uc_get_root()
        if not root:
            return "break"
        try:
            text = root.clipboard_get()
        except tk.TclError:
            return "break"
        try:
            if isinstance(self, tk.Text):
                if self.tag_ranges("sel"):
                    self.delete("sel.first", "sel.last")
                self.insert("insert", text)
            else:
                if self.selection_present():
                    self.delete("sel.first")
                self.insert("insert", text)
        except tk.TclError:
            pass
        return "break"

    def _uc_cut(self, event=None):
        root = self._uc_get_root()
        try:
            if isinstance(self, tk.Text):
                text = self.get("sel.first", "sel.last")
            else:
                text = self.selection_get()
            if text and root:
                root.clipboard_clear()
                root.clipboard_append(text)
                if isinstance(self, tk.Text):
                    self.delete("sel.first", "sel.last")
                else:
                    self.delete("sel.first")
        except tk.TclError:
            pass
        return "break"

    def _uc_select_all(self, event=None):
        try:
            if isinstance(self, tk.Text):
                self.tag_add("sel", "1.0", "end-1c")
                self.mark_set("insert", "1.0")
            else:
                self.select_range(0, "end")
                self.icursor("end")
        except tk.TclError:
            pass
        return "break"

    def _uc_show_menu(self, event):
        root = self._uc_get_root()
        if not root:
            return
        menu = tk.Menu(root, tearoff=0,
                       bg=EVRAZ_WHITE, fg=EVRAZ_BLACK,
                       activebackground=EVRAZ_YELLOW,
                       activeforeground=EVRAZ_BLACK)
        menu.add_command(label="Вырезать\tCtrl+X", command=self._uc_cut)
        menu.add_command(label="Копировать\tCtrl+C", command=self._uc_copy)
        menu.add_command(label="Вставить\tCtrl+V", command=self._uc_paste)
        menu.add_separator()
        menu.add_command(label="Выделить всё\tCtrl+A", command=self._uc_select_all)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()


# Наследуем от стандартных классов, чтобы бинды работали «из коробки»
class EvrazEntry(UniversalClipboardMixin, tk.Entry):
    pass

class EvrazText(UniversalClipboardMixin, tk.Text):
    pass


def make_entry(parent, **kw) -> EvrazEntry:
    """Создаёт Entry с универсальными биндами."""
    e = EvrazEntry(parent, **kw)
    e.attach_clipboard_bindings()
    return e


def make_text(parent, **kw) -> EvrazText:
    """Создаёт Text с универсальными биндами."""
    t = EvrazText(parent, **kw)
    t.attach_clipboard_bindings()
    return t


# ============================================================
# КАЛЕНДАРЬ EVRAZ (выбор даты / месяца)
# ============================================================
class EvrazDatePicker(tk.Toplevel):
    """
    Всплывающий календарь в фирменных цветах ЕВРАЗ.
    mode='date'  → выбор точной даты (YYYY-MM-DD)
    mode='month' → выбор месяца (YYYY-MM)
    """
    def __init__(self, master, initial: str = "", mode: str = "date",
                 on_select: Callable[[str], None] = None):
        super().__init__(master)
        self.title("Выбор даты" if mode == "date" else "Выбор месяца")
        self.mode = mode
        self.on_select = on_select
        self.result: Optional[str] = None

        # Парсим начальное значение
        today = date.today()
        if mode == "date" and re.match(r"^\d{4}-\d{2}-\d{2}$", initial):
            y, m, d = map(int, initial.split("-"))
            try:
                self.cur_date = date(y, m, d)
            except Exception:
                self.cur_date = today
        elif mode == "month" and re.match(r"^\d{4}-\d{2}$", initial):
            y, m = map(int, initial.split("-"))
            try:
                self.cur_date = date(y, m, 1)
            except Exception:
                self.cur_date = today.replace(day=1)
        else:
            self.cur_date = today if mode == "date" else today.replace(day=1)

        self.configure(bg=EVRAZ_WHITE)
        self.transient(master)
        self.grab_set()
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self._cancel)

        self._build_ui()
        self._render()

        # Позиционирование
        self.update_idletasks()
        try:
            x = master.winfo_rootx() + 50
            y = master.winfo_rooty() + 80
            self.geometry(f"+{x}+{y}")
        except Exception:
            pass

    def _build_ui(self):
        pad = 10
        main = tk.Frame(self, bg=EVRAZ_WHITE, padx=pad, pady=pad)
        main.pack(fill="both", expand=True)

        # Навигация
        nav = tk.Frame(main, bg=EVRAZ_WHITE)
        nav.pack(fill="x", pady=(0, 8))
        self.btn_prev = tk.Button(nav, text="◀", command=self._prev,
                                  bg=EVRAZ_GRAY_100, fg=EVRAZ_BLACK,
                                  activebackground=EVRAZ_YELLOW,
                                  relief="flat", font=(FONT_FALLBACK, 12, "bold"),
                                  width=3, cursor="hand2")
        self.btn_prev.pack(side="left")
        self.lbl_title = tk.Label(nav, text="", bg=EVRAZ_WHITE, fg=EVRAZ_BLACK,
                                  font=(FONT_FALLBACK, FONT_SIZE_NORMAL, "bold"))
        self.lbl_title.pack(side="left", expand=True)
        self.btn_next = tk.Button(nav, text="▶", command=self._next,
                                  bg=EVRAZ_GRAY_100, fg=EVRAZ_BLACK,
                                  activebackground=EVRAZ_YELLOW,
                                  relief="flat", font=(FONT_FALLBACK, 12, "bold"),
                                  width=3, cursor="hand2")
        self.btn_next.pack(side="right")

        # Сетка дней
        self.grid_frame = tk.Frame(main, bg=EVRAZ_WHITE)
        self.grid_frame.pack(fill="both", expand=True)

        # Кнопки
        btns = tk.Frame(main, bg=EVRAZ_WHITE)
        btns.pack(fill="x", pady=(10, 0))
        tk.Button(btns, text="Сегодня", command=self._today,
                  bg=EVRAZ_GRAY_100, fg=EVRAZ_BLACK,
                  activebackground=EVRAZ_YELLOW,
                  relief="flat", font=(FONT_FALLBACK, FONT_SIZE_SMALL),
                  padx=10, pady=4, cursor="hand2").pack(side="left")
        tk.Button(btns, text="Отмена", command=self._cancel,
                  bg=EVRAZ_GRAY_200, fg=EVRAZ_BLACK,
                  relief="flat", font=(FONT_FALLBACK, FONT_SIZE_SMALL),
                  padx=10, pady=4, cursor="hand2").pack(side="right", padx=(6, 0))
        tk.Button(btns, text="Выбрать", command=self._confirm,
                  bg=EVRAZ_ORANGE, fg=EVRAZ_WHITE,
                  activebackground=EVRAZ_RED,
                  relief="flat", font=(FONT_FALLBACK, FONT_SIZE_SMALL, "bold"),
                  padx=14, pady=4, cursor="hand2").pack(side="right")

    def _prev(self):
        y, m = self.cur_date.year, self.cur_date.month
        if m == 1:
            self.cur_date = date(y - 1, 12, 1)
        else:
            self.cur_date = date(y, m - 1, 1)
        self._render()

    def _next(self):
        y, m = self.cur_date.year, self.cur_date.month
        if m == 12:
            self.cur_date = date(y + 1, 1, 1)
        else:
            self.cur_date = date(y, m + 1, 1)
        self._render()

    def _today(self):
        today = date.today()
        if self.mode == "date":
            self.cur_date = today
        else:
            self.cur_date = today.replace(day=1)
        self._render()

    def _render(self):
        for w in self.grid_frame.winfo_children():
            w.destroy()

        y, m = self.cur_date.year, self.cur_date.month
        month_names = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
                       "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
        self.lbl_title.config(text=f"{month_names[m-1]} {y}")

        if self.mode == "month":
            # Режим выбора месяца — сетка 4×3
            for i, name in enumerate(month_names):
                r, c = divmod(i, 4)
                is_current = (y == self.cur_date.year and m == i + 1)
                btn = tk.Button(self.grid_frame, text=f"{name}\n{y}",
                                bg=EVRAZ_YELLOW if is_current else EVRAZ_WHITE,
                                fg=EVRAZ_BLACK,
                                activebackground=EVRAZ_ORANGE,
                                activeforeground=EVRAZ_WHITE,
                                relief="flat", font=(FONT_FALLBACK, FONT_SIZE_SMALL),
                                width=10, height=2, cursor="hand2",
                                command=lambda mm=i+1: self._pick_month(mm))
                btn.grid(row=r, column=c, padx=2, pady=2, sticky="nsew")
            return

        # Режим выбора даты
        day_names = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
        for c, dn in enumerate(day_names):
            color = EVRAZ_RED if c >= 5 else EVRAZ_BLACK
            tk.Label(self.grid_frame, text=dn, bg=EVRAZ_WHITE, fg=color,
                     font=(FONT_FALLBACK, FONT_SIZE_SMALL, "bold"),
                     width=4).grid(row=0, column=c, padx=1, pady=2)

        first_weekday, days_in_month = monthrange(y, m)
        row = 1
        col = first_weekday
        for day in range(1, days_in_month + 1):
            is_current = (day == self.cur_date.day)
            is_weekend = col >= 5
            bg = EVRAZ_ORANGE if is_current else EVRAZ_WHITE
            fg = EVRAZ_WHITE if is_current else (EVRAZ_RED if is_weekend else EVRAZ_BLACK)
            btn = tk.Button(self.grid_frame, text=str(day),
                            bg=bg, fg=fg,
                            activebackground=EVRAZ_YELLOW,
                            activeforeground=EVRAZ_BLACK,
                            relief="flat", font=(FONT_FALLBACK, FONT_SIZE_SMALL),
                            width=4, height=1, cursor="hand2",
                            command=lambda d=day: self._pick_day(d))
            btn.grid(row=row, column=col, padx=1, pady=1)
            col += 1
            if col == 7:
                col = 0
                row += 1

    def _pick_day(self, day: int):
        y, m = self.cur_date.year, self.cur_date.month
        self.cur_date = date(y, m, day)
        self._render()

    def _pick_month(self, month: int):
        y = self.cur_date.year
        self.cur_date = date(y, month, 1)
        self._confirm()

    def _confirm(self):
        if self.mode == "date":
            self.result = self.cur_date.strftime("%Y-%m-%d")
        else:
            self.result = self.cur_date.strftime("%Y-%m")
        if self.on_select:
            self.on_select(self.result)
        self.destroy()

    def _cancel(self):
        self.result = None
        self.destroy()


def make_date_field(parent, var: tk.StringVar, mode: str = "date",
                    font_tuple=None) -> tk.Frame:
    """
    Создаёт поле ввода даты с кнопкой-календарём справа.
    """
    if font_tuple is None:
        font_tuple = (FONT_FALLBACK, FONT_SIZE_NORMAL)
    frame = tk.Frame(parent, bg=EVRAZ_WHITE)
    entry = make_entry(frame, textvariable=var, width=12, font=font_tuple,
                       bg=EVRAZ_WHITE, fg=EVRAZ_BLACK,
                       insertbackground=EVRAZ_BLACK,
                       relief="solid", bd=1)
    entry.pack(side="left", fill="x", expand=True)

    def open_calendar():
        def on_pick(val):
            var.set(val)
        EvrazDatePicker(frame, initial=var.get().strip(),
                        mode=mode, on_select=on_pick)

    btn = tk.Button(frame, text="📅", command=open_calendar,
                    bg=EVRAZ_GRAY_100, fg=EVRAZ_BLACK,
                    activebackground=EVRAZ_YELLOW,
                    relief="flat", font=(FONT_FALLBACK, 11),
                    width=2, cursor="hand2")
    btn.pack(side="left", padx=(4, 0))
    return frame


# ============================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ПАРСИНГА
# ============================================================
def get_brand_font(root: tk.Tk) -> str:
    try:
        available = set(tkfont.families(root))
        if FONT_FAMILY in available:
            return FONT_FAMILY
    except Exception:
        pass
    return FONT_FALLBACK


def parse_month_from_header(cell_text: str) -> Optional[Tuple[str, int]]:
    pos_start = cell_text.find("за ")
    if pos_start == -1:
        return None
    pos_start += 3
    pos_end = cell_text.find(" г.")
    if pos_end == -1:
        pos_end = len(cell_text)
    month_year = cell_text[pos_start:pos_end].strip()
    parts = month_year.split()
    if len(parts) < 2:
        return None
    month_name = parts[0].capitalize()
    year_str = parts[1]
    if not year_str.isdigit():
        return None
    return month_name, int(year_str)


def month_name_to_number(month_name: str) -> int:
    months = {'Январь': 1, 'Февраль': 2, 'Март': 3, 'Апрель': 4, 'Май': 5, 'Июнь': 6,
              'Июль': 7, 'Август': 8, 'Сентябрь': 9, 'Октябрь': 10, 'Ноябрь': 11, 'Декабрь': 12}
    return months.get(month_name.capitalize(), 0)


def safe_float(val) -> float:
    if val is None or val == '':
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        val = val.replace(',', '.').strip()
        try:
            return float(val)
        except ValueError:
            return 0.0
    return 0.0


def split_code_hours(value: str) -> Tuple[str, float]:
    if '/' in value:
        parts = value.split('/')
        code = parts[0].strip()
        hours_str = parts[1].strip().replace(',', '.')
        try:
            hours = float(hours_str)
        except ValueError:
            hours = 0.0
        return code, hours
    return value.strip(), 0.0


def is_numeric_string(s: str) -> bool:
    return bool(re.fullmatch(r'[\d,\.]+', s.strip()))


def file_md5(path: str) -> str:
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b''):
            h.update(chunk)
    return h.hexdigest()


def detect_excel_engine(file_path: str):
    """Возвращает движок pandas в зависимости от расширения."""
    ext = os.path.splitext(file_path)[1].lower()
    if ext == '.xlsx':
        return 'openpyxl'
    return 'xlrd'


# ============================================================
# ИЗВЛЕЧЕНИЕ ЗАПИСЕЙ ИЗ .XLS / .XLSX
# ============================================================
def extract_records_from_excel(file_path: str, log_func=None) -> Optional[Dict[str, Any]]:
    filename = os.path.basename(file_path)
    engine = detect_excel_engine(file_path)
    try:
        xls = pd.ExcelFile(file_path, engine=engine)
    except Exception as e:
        if log_func: log_func(f"  [!] Не удалось открыть {filename}: {e}")
        return None

    sheet_name = None
    for name in xls.sheet_names:
        if 'Табель' in name:
            sheet_name = name
            break
    if sheet_name is None:
        if log_func: log_func(f"  [!] В файле {filename} не найден лист 'Табель'")
        return None

    df_raw = pd.read_excel(xls, sheet_name=sheet_name, header=None)
    if df_raw.shape[1] < 53:
        for _ in range(53 - df_raw.shape[1]):
            df_raw[len(df_raw.columns)] = ''
    else:
        df_raw = df_raw.iloc[:, :53]

    header_cell = None
    for _, row in df_raw.iterrows():
        for cell in row:
            if isinstance(cell, str) and 'Отметки о явках' in cell:
                header_cell = cell
                break
        if header_cell:
            break
    if header_cell is None:
        if log_func: log_func(f"  [!] Не найден заголовок периода в {filename}")
        return None

    my = parse_month_from_header(header_cell)
    if my is None:
        if log_func: log_func(f"  [!] Не удалось определить месяц/год в {filename}")
        return None
    month_name, year = my
    month_num = month_name_to_number(month_name)
    if month_num == 0:
        if log_func: log_func(f"  [!] Неизвестный месяц: {month_name}")
        return None
    month_iso = f"{year}-{month_num:02d}"

    data_start = None
    for idx in range(4, len(df_raw)):
        val = df_raw.iloc[idx, 0]
        if isinstance(val, (int, float)) and val > 0:
            data_start = idx
            break
    if data_start is None:
        if log_func: log_func(f"  [!] Не найдены строки сотрудников в {filename}")
        return None

    stop_row = len(df_raw)
    for idx in range(data_start, len(df_raw)):
        cell_b = df_raw.iloc[idx, 1]
        if isinstance(cell_b, str) and ('ИТОГО' in cell_b or 'Основания отсутствия' in cell_b):
            stop_row = idx
            break

    df_data = df_raw.iloc[data_start:stop_row].copy().reset_index(drop=True)
    employees = []
    current = []
    for _, row in df_data.iterrows():
        a_val = row.iloc[0]
        if pd.notna(a_val) and isinstance(a_val, (int, float)) and a_val > 0:
            if current:
                employees.append(current)
            current = [row]
        else:
            if current:
                current.append(row)
    if current:
        employees.append(current)

    daily_records, hours_records, absence_records = [], [], []
    seen_emp_ids = set()
    warnings: List[Dict[str, Any]] = []

    for emp_rows in employees:
        if not emp_rows:
            continue
        main_row = emp_rows[0]
        full_name = str(main_row.iloc[1]).strip() if pd.notna(main_row.iloc[1]) else ''
        grade = str(main_row.iloc[2]).strip() if pd.notna(main_row.iloc[2]) else ''
        emp_id = str(main_row.iloc[3]).strip() if pd.notna(main_row.iloc[3]) else ''
        if not emp_id or emp_id == 'nan':
            continue
        if emp_id in seen_emp_ids:
            warnings.append({
                'файл': filename, 'табельный': emp_id, 'фио': full_name,
                'тип': 'Дубль табельного номера', 'детали': 'Повтор в одном файле'
            })
            continue
        seen_emp_ids.add(emp_id)

        position = str(main_row.iloc[4]).strip() if pd.notna(main_row.iloc[4]) else ''
        if not position and len(emp_rows) > 1:
            pos_val = emp_rows[1].iloc[4]
            if pd.notna(pos_val):
                position = str(pos_val).strip()

        main_marks = {}
        for day_idx in range(5, 36):
            day_num = day_idx - 4
            val = main_row.iloc[day_idx]
            if pd.notna(val) and str(val).strip() != '':
                main_marks[day_num] = str(val).strip()

        extra_marks = {}
        for extra_row in emp_rows[1:]:
            for day_idx in range(5, 36):
                day_num = day_idx - 4
                val = extra_row.iloc[day_idx]
                if pd.notna(val) and str(val).strip() != '':
                    extra_marks.setdefault(day_num, []).append(str(val).strip())

        all_days = set(main_marks.keys()) | set(extra_marks.keys())
        day_hours_sum = 0.0
        for day_num in sorted(all_days):
            values = []
            if day_num in main_marks:
                values.append(main_marks[day_num])
            if day_num in extra_marks:
                values.extend(extra_marks[day_num])
            for v in values:
                if is_numeric_string(v):
                    hours, code = safe_float(v), ''
                elif '/' in v:
                    code, hours = split_code_hours(v)
                else:
                    code, hours = v, 0.0
                day_hours_sum += hours
                work_date = f"{month_iso}-{day_num:02d}"
                daily_records.append({
                    'emp_id': emp_id, 'month_iso': month_iso, 'day': day_num,
                    'work_date': work_date, 'hours': hours, 'code': code,
                    'full_name': full_name, 'position': position, 'grade': grade,
                })

        def gv(idx, row=main_row):
            return row.iloc[idx] if idx < len(row) else None

        total_hours_from_summary = safe_float(gv(37))
        if abs(day_hours_sum - total_hours_from_summary) > 0.5 and total_hours_from_summary > 0:
            warnings.append({
                'файл': filename, 'табельный': emp_id, 'фио': full_name,
                'тип': 'Расхождение часов',
                'детали': f'Сумма по дням: {day_hours_sum:.2f}, в итогах: {total_hours_from_summary:.2f}'
            })

        hours_records.append({
            'emp_id': emp_id, 'month_iso': month_iso,
            'full_name': full_name, 'position': position,
            'total_shifts': safe_float(gv(36)), 'total_hours': total_hours_from_summary,
            'overtime': safe_float(gv(38)), 'weekend_holiday': safe_float(gv(39)),
            'night': safe_float(gv(40)), 'rework': safe_float(gv(42)),
            'evening': safe_float(gv(43)),
        })
        absence_records.append({
            'emp_id': emp_id, 'month_iso': month_iso,
            'full_name': full_name, 'position': position,
            'total_absence': safe_float(gv(44)),
            'regular_vacation': safe_float(gv(45)),
            'study_vacation': safe_float(gv(46)),
            'maternity_vacation': safe_float(gv(47)),
            'unpaid_vacation': safe_float(gv(48)),
            'sick_leave': safe_float(gv(49)),
            'collective_vacation': safe_float(gv(50)),
            'donor_days': safe_float(gv(51)),
            'weekend_holiday_by_schedule': safe_float(gv(52)),
        })

    legend_records = None
    for name in xls.sheet_names:
        if 'обознач' in name.lower():
            legend_df = pd.read_excel(xls, sheet_name=name, header=None)
            legend_records = []
            for _, row in legend_df.iterrows():
                vals = [str(v).strip() for v in row if pd.notna(v) and str(v).strip() != '']
                if len(vals) >= 2:
                    legend_records.append((vals[0], vals[1]))
            break

    return {
        'month_iso': month_iso,
        'source_file': filename,
        'daily': daily_records,
        'hours': hours_records,
        'absence': absence_records,
        'legend': legend_records,
        'warnings': warnings,
    }


# ============================================================
# БАЗА ДАННЫХ SQLITE
# ============================================================
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS periods (
    month_iso   TEXT PRIMARY KEY,
    loaded_at   TEXT,
    source_file TEXT,
    rows_count  INTEGER DEFAULT 0,
    checksum    TEXT
);
CREATE TABLE IF NOT EXISTS daily_attendance (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    emp_id    TEXT NOT NULL,
    month_iso TEXT NOT NULL,
    day       INTEGER NOT NULL,
    work_date TEXT NOT NULL,
    hours     REAL DEFAULT 0,
    code      TEXT DEFAULT '',
    full_name TEXT,
    position  TEXT,
    grade     TEXT
);
CREATE INDEX IF NOT EXISTS idx_daily_work_date ON daily_attendance(work_date);
CREATE INDEX IF NOT EXISTS idx_daily_code      ON daily_attendance(code);
CREATE INDEX IF NOT EXISTS idx_daily_emp       ON daily_attendance(emp_id);
CREATE INDEX IF NOT EXISTS idx_daily_position  ON daily_attendance(position);
CREATE INDEX IF NOT EXISTS idx_daily_month     ON daily_attendance(month_iso);

CREATE TABLE IF NOT EXISTS summary_hours (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    emp_id          TEXT NOT NULL,
    month_iso       TEXT NOT NULL,
    full_name       TEXT,
    position        TEXT,
    total_shifts    REAL, total_hours REAL, overtime REAL,
    weekend_holiday REAL, night REAL, rework REAL, evening REAL
);
CREATE INDEX IF NOT EXISTS idx_sh_month ON summary_hours(month_iso);
CREATE INDEX IF NOT EXISTS idx_sh_emp   ON summary_hours(emp_id);

CREATE TABLE IF NOT EXISTS summary_absence (
    id                          INTEGER PRIMARY KEY AUTOINCREMENT,
    emp_id                      TEXT NOT NULL,
    month_iso                   TEXT NOT NULL,
    full_name                   TEXT,
    position                    TEXT,
    total_absence               REAL,
    regular_vacation            REAL,
    study_vacation              REAL,
    maternity_vacation          REAL,
    unpaid_vacation             REAL,
    sick_leave                  REAL,
    collective_vacation         REAL,
    donor_days                  REAL,
    weekend_holiday_by_schedule REAL
);
CREATE INDEX IF NOT EXISTS idx_sa_month ON summary_absence(month_iso);
CREATE INDEX IF NOT EXISTS idx_sa_emp   ON summary_absence(emp_id);

CREATE TABLE IF NOT EXISTS code_legend (
    code        TEXT PRIMARY KEY,
    description TEXT
);
"""


def open_db(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.executescript(SCHEMA_SQL)
    return conn


def get_db_stats(conn: Optional[sqlite3.Connection]) -> Dict[str, Any]:
    if conn is None:
        return {}
    try:
        periods = conn.execute("SELECT COUNT(*) FROM periods").fetchone()[0]
        daily = conn.execute("SELECT COUNT(*) FROM daily_attendance").fetchone()[0]
        hours = conn.execute("SELECT COUNT(*) FROM summary_hours").fetchone()[0]
        absences = conn.execute("SELECT COUNT(*) FROM summary_absence").fetchone()[0]
        date_min, date_max = conn.execute(
            "SELECT MIN(work_date), MAX(work_date) FROM daily_attendance"
        ).fetchone()
        return {
            'periods': periods, 'daily': daily, 'hours': hours,
            'absences': absences, 'date_min': date_min, 'date_max': date_max,
        }
    except Exception:
        return {}


def get_periods_list(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    try:
        rows = conn.execute(
            "SELECT month_iso, loaded_at, source_file, rows_count, checksum "
            "FROM periods ORDER BY month_iso DESC"
        ).fetchall()
        return [
            {'month_iso': r[0], 'loaded_at': r[1], 'source_file': r[2],
             'rows_count': r[3], 'checksum': r[4]}
            for r in rows
        ]
    except Exception:
        return []


def delete_period(conn: sqlite3.Connection, month_iso: str):
    conn.execute("DELETE FROM daily_attendance WHERE month_iso=?", (month_iso,))
    conn.execute("DELETE FROM summary_hours WHERE month_iso=?", (month_iso,))
    conn.execute("DELETE FROM summary_absence WHERE month_iso=?", (month_iso,))
    conn.execute("DELETE FROM periods WHERE month_iso=?", (month_iso,))
    conn.commit()


def load_file_to_db(conn: sqlite3.Connection, file_path: str,
                    overwrite: bool = False, log_func=None) -> str:
    records = extract_records_from_excel(file_path, log_func)
    if records is None:
        return 'error'
    month_iso = records['month_iso']
    existing = conn.execute(
        "SELECT source_file FROM periods WHERE month_iso=?", (month_iso,)
    ).fetchone()
    if existing and not overwrite:
        if log_func:
            log_func(f"  -> Пропуск: месяц {month_iso} уже в БД (источник: {existing[0]})")
        return 'skipped'
    try:
        if existing and overwrite:
            delete_period(conn, month_iso)
        conn.executemany(
            "INSERT INTO daily_attendance "
            "(emp_id, month_iso, day, work_date, hours, code, full_name, position, grade) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [(r['emp_id'], r['month_iso'], r['day'], r['work_date'], r['hours'],
              r['code'], r['full_name'], r['position'], r['grade'])
             for r in records['daily']]
        )
        conn.executemany(
            "INSERT INTO summary_hours "
            "(emp_id, month_iso, full_name, position, total_shifts, total_hours, "
            " overtime, weekend_holiday, night, rework, evening) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [(r['emp_id'], r['month_iso'], r['full_name'], r['position'],
              r['total_shifts'], r['total_hours'], r['overtime'], r['weekend_holiday'],
              r['night'], r['rework'], r['evening'])
             for r in records['hours']]
        )
        conn.executemany(
            "INSERT INTO summary_absence "
            "(emp_id, month_iso, full_name, position, total_absence, regular_vacation, "
            " study_vacation, maternity_vacation, unpaid_vacation, sick_leave, "
            " collective_vacation, donor_days, weekend_holiday_by_schedule) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [(r['emp_id'], r['month_iso'], r['full_name'], r['position'],
              r['total_absence'], r['regular_vacation'], r['study_vacation'],
              r['maternity_vacation'], r['unpaid_vacation'], r['sick_leave'],
              r['collective_vacation'], r['donor_days'],
              r['weekend_holiday_by_schedule'])
             for r in records['absence']]
        )
        if records.get('legend'):
            conn.executemany(
                "INSERT INTO code_legend (code, description) VALUES (?, ?) "
                "ON CONFLICT(code) DO UPDATE SET description=excluded.description",
                records['legend']
            )
        conn.execute(
            "INSERT INTO periods (month_iso, loaded_at, source_file, rows_count, checksum) "
            "VALUES (?, ?, ?, ?, ?)",
            (month_iso, datetime.now().isoformat(), records['source_file'],
             len(records['daily']), file_md5(file_path))
        )
        conn.commit()
        return 'loaded'
    except Exception as e:
        conn.rollback()
        if log_func:
            log_func(f"  [!] Ошибка записи в БД: {e}")
        return 'error'


# ============================================================
# КОНСТРУКТОР ЗАПРОСОВ
# ============================================================
DAILY_GROUPINGS = {'detailed', 'by_employee', 'by_position_month', 'by_month', 'by_code'}


def build_common_where(filters: Dict[str, Any]) -> Tuple[List[str], List[Any]]:
    clauses, params = [], []
    if filters.get('month_from'):
        clauses.append("month_iso >= ?"); params.append(filters['month_from'])
    if filters.get('month_to'):
        clauses.append("month_iso <= ?"); params.append(filters['month_to'])
    if filters.get('date_from'):
        clauses.append("work_date >= ?"); params.append(filters['date_from'])
    if filters.get('date_to'):
        clauses.append("work_date <= ?"); params.append(filters['date_to'])
    if filters.get('positions'):
        ph = ",".join("?" * len(filters['positions']))
        clauses.append(f"position IN ({ph})"); params.extend(filters['positions'])
    if filters.get('name_search'):
        clauses.append("full_name LIKE ?"); params.append(f"%{filters['name_search']}%")
    if filters.get('emp_id'):
        clauses.append("emp_id = ?"); params.append(filters['emp_id'])
    return clauses, params


def build_query(filters: Dict[str, Any], grouping: str) -> Tuple[str, List[Any]]:
    common_clauses, common_params = build_common_where(filters)
    if grouping in DAILY_GROUPINGS:
        clauses, params = list(common_clauses), list(common_params)
        if filters.get('codes'):
            ph = ",".join("?" * len(filters['codes']))
            clauses.append(f"code IN ({ph})"); params.extend(filters['codes'])
        where = " AND ".join(clauses) if clauses else "1=1"
        if grouping == 'detailed':
            sql = (f'SELECT month_iso AS "Месяц", day AS "День", work_date AS "Дата", '
                   f'emp_id AS "Табельный номер", full_name AS "ФИО", '
                   f'position AS "Должность", code AS "Код", ROUND(hours, 2) AS "Часы" '
                   f'FROM daily_attendance WHERE {where} ORDER BY work_date, emp_id')
        elif grouping == 'by_employee':
            sql = (f'SELECT emp_id AS "Табельный номер", full_name AS "ФИО", '
                   f'position AS "Должность", COUNT(DISTINCT month_iso) AS "Месяцев", '
                   f'ROUND(SUM(hours), 2) AS "Всего часов", '
                   f'SUM(CASE WHEN hours > 0 THEN 1 ELSE 0 END) AS "Дней с часами", '
                   f"SUM(CASE WHEN code != '' AND code != 'Я' THEN 1 ELSE 0 END) "
                   f'AS "Дней отсутствия" '
                   f'FROM daily_attendance WHERE {where} '
                   f'GROUP BY emp_id, full_name, position ORDER BY "Всего часов" DESC')
        elif grouping == 'by_position_month':
            sql = (f'SELECT month_iso AS "Месяц", position AS "Должность", '
                   f'COUNT(DISTINCT emp_id) AS "Сотрудников", '
                   f'ROUND(SUM(hours), 2) AS "Всего часов", COUNT(*) AS "Записей" '
                   f'FROM daily_attendance WHERE {where} '
                   f'GROUP BY month_iso, position ORDER BY month_iso, position')
        elif grouping == 'by_month':
            sql = (f'SELECT month_iso AS "Месяц", '
                   f'COUNT(DISTINCT emp_id) AS "Сотрудников", '
                   f'ROUND(SUM(hours), 2) AS "Всего часов", COUNT(*) AS "Записей" '
                   f'FROM daily_attendance WHERE {where} '
                   f'GROUP BY month_iso ORDER BY month_iso')
        else:
            sql = (f'SELECT emp_id AS "Табельный номер", full_name AS "ФИО", '
                   f'position AS "Должность", code AS "Код", '
                   f'COUNT(*) AS "Дней", ROUND(SUM(hours), 2) AS "Часов" '
                   f'FROM daily_attendance WHERE {where} '
                   f'GROUP BY emp_id, full_name, position, code ORDER BY emp_id, code')
        return sql, params

    if grouping == 'summary_hours':
        where = " AND ".join(common_clauses) if common_clauses else "1=1"
        sql = (f'SELECT month_iso AS "Месяц", emp_id AS "Табельный номер", '
               f'full_name AS "ФИО", position AS "Должность", '
               f'total_shifts AS "Смен", ROUND(total_hours, 2) AS "Часов", '
               f'overtime AS "Сверхурочные", weekend_holiday AS "Вых/празд", '
               f'night AS "Ночные", rework AS "Переработка", evening AS "Вечерние" '
               f'FROM summary_hours WHERE {where} ORDER BY month_iso, emp_id')
        return sql, common_params

    if grouping == 'summary_absence':
        where = " AND ".join(common_clauses) if common_clauses else "1=1"
        sql = (f'SELECT month_iso AS "Месяц", emp_id AS "Табельный номер", '
               f'full_name AS "ФИО", position AS "Должность", '
               f'total_absence AS "Неявок", regular_vacation AS "Очер.отпуск", '
               f'study_vacation AS "Учебн.отпуск", maternity_vacation AS "Роды", '
               f'unpaid_vacation AS "Без ЗП", sick_leave AS "Болезнь", '
               f'collective_vacation AS "Колдоговор", donor_days AS "Донорские", '
               f'weekend_holiday_by_schedule AS "Вых.по графику" '
               f'FROM summary_absence WHERE {where} ORDER BY month_iso, emp_id')
        return sql, common_params

    return "SELECT 1", []


def run_query_df(conn: sqlite3.Connection, filters: Dict[str, Any],
                 grouping: str) -> pd.DataFrame:
    sql, params = build_query(filters, grouping)
    return pd.read_sql_query(sql, conn, params=params)


# ============================================================
# ШАБЛОНЫ SQL
# ============================================================
SQL_TEMPLATES = {
    "Сводка по должностям за год": (
        "SELECT position, ROUND(SUM(hours), 2) AS total_hours\n"
        "FROM daily_attendance\n"
        "WHERE month_iso BETWEEN '2024-01' AND '2024-12'\n"
        "GROUP BY position\n"
        "ORDER BY total_hours DESC;"
    ),
    "Потери рабочего времени (болезни, отпуска)": (
        "SELECT t.position, c.description AS reason,\n"
        "       COUNT(DISTINCT t.emp_id) AS affected_employees,\n"
        "       COUNT(*) AS total_records,\n"
        "       SUM(t.hours) AS total_hours\n"
        "FROM daily_attendance t\n"
        "JOIN code_legend c ON t.code = c.code\n"
        "WHERE t.code IN ('Б', 'ДО', 'ПР', 'НН')\n"
        "GROUP BY t.position, c.description\n"
        "ORDER BY total_records DESC;"
    ),
    "Топ-20 сотрудников по переработкам": (
        "SELECT full_name, position, month_iso,\n"
        "       ROUND(overtime, 2) AS overtime,\n"
        "       ROUND(weekend_holiday, 2) AS weekend_holiday\n"
        "FROM summary_hours\n"
        "WHERE overtime > 0 OR weekend_holiday > 0\n"
        "ORDER BY overtime DESC\n"
        "LIMIT 20;"
    ),
    "Сверка часов по дням и итогов": (
        "SELECT d.emp_id, d.full_name, d.month_iso,\n"
        "       ROUND(SUM(d.hours), 2) AS sum_daily,\n"
        "       ROUND(MAX(s.total_hours), 2) AS summary_total,\n"
        "       ROUND(SUM(d.hours) - MAX(s.total_hours), 2) AS diff\n"
        "FROM daily_attendance d\n"
        "LEFT JOIN summary_hours s ON d.emp_id = s.emp_id AND d.month_iso = s.month_iso\n"
        "GROUP BY d.emp_id, d.month_iso\n"
        "HAVING ABS(diff) > 0.5\n"
        "ORDER BY ABS(diff) DESC;"
    ),
    "Сотрудники с максимальным числом больничных дней": (
        "SELECT full_name, position, month_iso,\n"
        "       sick_leave AS sick_days\n"
        "FROM summary_absence\n"
        "WHERE sick_leave > 0\n"
        "ORDER BY sick_leave DESC\n"
        "LIMIT 30;"
    ),
}


# ============================================================
# СХЕМА БД ДЛЯ ИИ
# ============================================================
AI_PROMPT_SCHEMA = """
# Схема базы данных tabel_warehouse.db (SQLite 3)

## Таблица daily_attendance — ежедневные отметки
- id INTEGER PK
- emp_id TEXT — табельный номер
- month_iso TEXT — месяц YYYY-MM
- day INTEGER — день месяца (1..31)
- work_date TEXT — полная дата YYYY-MM-DD
- hours REAL — отработано часов
- code TEXT — код табеля (пустая строка = явка без кода)
- full_name TEXT — ФИО
- position TEXT — должность
- grade TEXT — разряд

## Таблица summary_hours — месячные итоги по часам
- emp_id, month_iso, full_name, position
- total_shifts REAL, total_hours REAL
- overtime REAL — сверхурочные
- weekend_holiday REAL — выходные/праздничные
- night REAL — ночные
- rework REAL — переработка
- evening REAL — вечерние

## Таблица summary_absence — месячные итоги по неявкам
- emp_id, month_iso, full_name, position
- total_absence, regular_vacation (очередной), study_vacation (учебный),
  maternity_vacation (роды), unpaid_vacation (без ЗП), sick_leave (больничный),
  collective_vacation (колдоговор), donor_days, weekend_holiday_by_schedule

## Таблица code_legend — справочник кодов табеля
- code TEXT PK, description TEXT

## Таблица periods — реестр загруженных месяцев
- month_iso TEXT PK, loaded_at TEXT, source_file TEXT, rows_count INTEGER, checksum TEXT

## Правила SQL
- SQLite: нет DATE_TRUNC/EXTRACT; используй substr(month_iso,1,4) для года.
- Период фильтруй через month_iso (YYYY-MM), точный диапазон — через work_date (YYYY-MM-DD).
- Явка: hours > 0 и code = '' (или code = 'Я').
- Уникальные сотрудники: COUNT(DISTINCT emp_id).
- Сумма часов: SUM(hours).
- Для JOIN «сотрудник × месяц»: по (emp_id, month_iso).
- Не используй SELECT * для больших выгрузок.
""".strip()


# ============================================================
# ГЛАВНОЕ ПРИЛОЖЕНИЕ
# ============================================================
class EvrazTabelDBApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.brand_font = get_brand_font(root)
        self.db_path: Optional[str] = None
        self.db_conn: Optional[sqlite3.Connection] = None
        self.cfg = load_config()

        self.root.title("ЕВРАЗ | Табели v4 — три мастера")
        self.root.geometry("1360x900")
        self.root.minsize(1100, 760)

        self.style = apply_tk_theme(self.root, base_font=self.brand_font)
        self._configure_styles()

        # Общие переменные
        default_dir = r"C:\my_python\tabel" if os.path.exists(r"C:\my_python\tabel") else os.getcwd()
        default_in = os.path.join(default_dir, "input")
        if not os.path.exists(default_in):
            default_in = default_dir
        default_db = self.cfg.get("last_db") or os.path.join(default_dir, "tabel_warehouse.db")

        self.input_dir_var = tk.StringVar(value=default_in)
        self.db_path_var = tk.StringVar(value=default_db)
        self.overwrite_var = tk.BooleanVar(value=True)
        self.recursive_search_var = tk.BooleanVar(value=False)

        # Мастер 1
        self.m1_format_var = tk.StringVar(value="xlsx")
        self.m1_period_from_var = tk.StringVar()
        self.m1_period_to_var = tk.StringVar()

        # Мастер 3 — фильтры
        self.month_from_var = tk.StringVar()
        self.month_to_var = tk.StringVar()
        self.date_from_var = tk.StringVar()
        self.date_to_var = tk.StringVar()
        self.name_search_var = tk.StringVar()
        self.emp_id_var = tk.StringVar()
        self.grouping_var = tk.StringVar(value='detailed')

        self._positions_box = None
        self._codes_box = None
        self._positions_filter_var = tk.StringVar()
        self._preview_df: Optional[pd.DataFrame] = None

        # SQL
        self._sql_df: Optional[pd.DataFrame] = None
        self._sql_last_elapsed_ms: float = 0.0
        self._sql_history: List[str] = []
        self.sql_text: Optional[tk.Text] = None
        self._history_combo: Optional[ttk.Combobox] = None
        self._template_combo: Optional[ttk.Combobox] = None
        self._sql_worker: Optional[threading.Thread] = None
        self._sql_cancel_flag = threading.Event()

        self._build_ui()
        self._enable_work_tabs(False)
        self._update_status_db()

        # Автооткрытие последней БД, если она валидна
        last_db = self.cfg.get("last_db")
        if last_db and os.path.isfile(last_db):
            self._try_open_db_silent(last_db)

        self.root.after(200, self._startup_dialog)

    # --------------------------------------------------------
    def _configure_styles(self):
        s = self.style
        s.configure("Card.TLabelframe", background=EVRAZ_WHITE,
                    bordercolor=EVRAZ_GRAY_200, relief="solid", borderwidth=1)
        s.configure("Card.TLabelframe.Label", background=EVRAZ_WHITE,
                    foreground=EVRAZ_BLACK,
                    font=(self.brand_font, FONT_SIZE_NORMAL, "bold"))
        s.configure("Secondary.TButton", background=EVRAZ_GRAY_100,
                    foreground=EVRAZ_BLACK, borderwidth=1, padding=(10, 5))
        s.map("Secondary.TButton",
              background=[("active", EVRAZ_GRAY_200), ("disabled", EVRAZ_GRAY_100)],
              foreground=[("disabled", EVRAZ_GRAY_400)])
        s.configure("TCheckbutton", background=EVRAZ_WHITE, foreground=EVRAZ_BLACK,
                    font=(self.brand_font, FONT_SIZE_NORMAL))
        s.configure("TRadiobutton", background=EVRAZ_WHITE, foreground=EVRAZ_BLACK,
                    font=(self.brand_font, FONT_SIZE_SMALL))
        s.configure("Evraz.Horizontal.TProgressbar",
                    troughcolor=EVRAZ_GRAY_100, background=EVRAZ_ORANGE,
                    bordercolor=EVRAZ_GRAY_200, lightcolor=EVRAZ_ORANGE,
                    darkcolor=EVRAZ_ORANGE)

    # --------------------------------------------------------
    def _build_ui(self):
        main = ttk.Frame(self.root, padding=16)
        main.pack(fill="both", expand=True)

        # Шапка
        header = ttk.Frame(main)
        header.pack(fill="x", pady=(0, 10))
        logo = create_logo_label_tk(header, height=42, bg=EVRAZ_WHITE)
        logo.pack(side="left")
        title_block = ttk.Frame(header)
        title_block.pack(side="left", padx=(16, 0))
        ttk.Label(title_block, text="Табели v4 — три мастера",
                  font=(self.brand_font, FONT_SIZE_HEADER, "bold"),
                  foreground=EVRAZ_BLACK).pack(anchor="w")
        ttk.Label(title_block,
                  text="1) Сборка датасета  •  2) Сборка БД  •  3) SQL и срезы",
                  font=(self.brand_font, FONT_SIZE_SMALL),
                  foreground=EVRAZ_GRAY_600).pack(anchor="w")
        brand_art_blocks_tk(header, orientation="horizontal", size=14).pack(
            side="right", anchor="n")

        tk.Frame(main, bg=EVRAZ_GRAY_200, height=1).pack(fill="x", pady=(0, 10))

        # Notebook
        self.notebook = ttk.Notebook(main)
        self.notebook.pack(fill="both", expand=True)

        self.tab_m1 = ttk.Frame(self.notebook, padding=10)
        self.tab_m2 = ttk.Frame(self.notebook, padding=10)
        self.tab_m3 = ttk.Frame(self.notebook, padding=10)

        self.notebook.add(self.tab_m1, text="  1. Сборка датасета  ")
        self.notebook.add(self.tab_m2, text="  2. Сборка БД  ")
        self.notebook.add(self.tab_m3, text="  3. Работа с БД  ")

        self._build_master1()
        self._build_master2()
        self._build_master3()

        # Статус-бар
        status = ttk.Frame(main)
        status.pack(fill="x", pady=(8, 0))
        self.status_var = tk.StringVar(value="○ База данных не открыта")
        ttk.Label(status, textvariable=self.status_var,
                  font=(self.brand_font, FONT_SIZE_SMALL),
                  foreground=EVRAZ_GRAY_600).pack(side="left")

    # ========================================================
    # МАСТЕР 1 — СБОРКА ДАТАСЕТА
    # ========================================================
    def _build_master1(self):
        tab = self.tab_m1

        info = ttk.LabelFrame(tab, text="Описание мастера",
                              style="Card.TLabelframe", padding=10)
        info.pack(fill="x", pady=(0, 10))
        ttk.Label(info,
                  text="Собирает все табели (.xls / .xlsx) из указанной папки в единый "
                       "плоский датасет без создания базы данных. "
                       "Результат — Excel (несколько листов), CSV или Parquet. "
                       "Дополнительно формируется лист «Предупреждения» с расхождениями часов и дублями.",
                  font=(self.brand_font, FONT_SIZE_NORMAL),
                  foreground=EVRAZ_BLACK, wraplength=1100, justify="left").pack(anchor="w")

        paths = ttk.LabelFrame(tab, text="Исходные данные",
                               style="Card.TLabelframe", padding=12)
        paths.pack(fill="x", pady=(0, 10))

        r1 = ttk.Frame(paths); r1.pack(fill="x", pady=(0, 6))
        ttk.Label(r1, text="Папка с табелями:", width=22).pack(side="left")
        e1 = make_entry(r1, textvariable=self.input_dir_var,
                        font=(self.brand_font, FONT_SIZE_NORMAL),
                        bg=EVRAZ_WHITE, fg=EVRAZ_BLACK,
                        insertbackground=EVRAZ_BLACK, relief="solid", bd=1)
        e1.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(r1, text="Выбрать...", style="Secondary.TButton",
                   command=self._m1_browse_input).pack(side="right")

        r2 = ttk.Frame(paths); r2.pack(fill="x")
        ttk.Checkbutton(r2, text="Искать во вложенных папках",
                        variable=self.recursive_search_var).pack(side="left", padx=(0, 16))
        ttk.Label(r2, text="Период с:").pack(side="left")
        make_date_field(r2, self.m1_period_from_var, mode="month").pack(
            side="left", padx=(6, 12))
        ttk.Label(r2, text="по:").pack(side="left")
        make_date_field(r2, self.m1_period_to_var, mode="month").pack(
            side="left", padx=(6, 12))
        ttk.Label(r2, text="Формат:").pack(side="left")
        fmt_cb = ttk.Combobox(r2, textvariable=self.m1_format_var,
                              values=["xlsx", "csv", "parquet"],
                              state="readonly", width=10,
                              font=(self.brand_font, FONT_SIZE_NORMAL))
        fmt_cb.pack(side="left", padx=(6, 0))

        act = ttk.Frame(tab); act.pack(fill="x", pady=(0, 10))
        self.btn_m1_run = ttk.Button(act, text="▶ Собрать датасет",
                                     command=self._m1_run)
        self.btn_m1_run.pack(side="left")
        ttk.Button(act, text="Очистить фильтры", style="Secondary.TButton",
                   command=self._m1_clear_filters).pack(side="left", padx=(8, 0))

        self.m1_progress_var = tk.IntVar(value=0)
        ttk.Progressbar(tab, variable=self.m1_progress_var, maximum=100,
                        style="Evraz.Horizontal.TProgressbar").pack(fill="x", pady=(0, 10))

        self.m1_summary_var = tk.StringVar(value="Ожидание запуска.")
        ttk.Label(tab, textvariable=self.m1_summary_var,
                  font=(self.brand_font, FONT_SIZE_NORMAL),
                  foreground=EVRAZ_BLACK).pack(anchor="w", pady=(0, 6))

        log_frame = ttk.LabelFrame(tab, text="Журнал сборки",
                                   style="Card.TLabelframe", padding=8)
        log_frame.pack(fill="both", expand=True)
        border = tk.Frame(log_frame, bg=EVRAZ_GRAY_200, bd=1, relief="solid")
        border.pack(fill="both", expand=True)
        self.m1_log = make_text(border, state="disabled",
                                font=(self.brand_font, FONT_SIZE_SMALL),
                                wrap="word", bg=EVRAZ_GRAY_100, fg=EVRAZ_BLACK,
                                borderwidth=0, highlightthickness=0,
                                padx=8, pady=8)
        self.m1_log.pack(fill="both", expand=True)

    def _m1_browse_input(self):
        init = self.input_dir_var.get()
        if not os.path.exists(init):
            init = os.getcwd()
        d = filedialog.askdirectory(title="Выберите папку с табелями", initialdir=init)
        if d:
            self.input_dir_var.set(os.path.normpath(d))

    def _m1_clear_filters(self):
        self.m1_period_from_var.set("")
        self.m1_period_to_var.set("")

    def _m1_log(self, msg: str):
        def _do():
            self.m1_log.configure(state="normal")
            self.m1_log.insert("end", msg + "\n")
            self.m1_log.see("end")
            self.m1_log.configure(state="disabled")
        self.root.after(0, _do)

    def _m1_set_progress(self, v: int):
        self.root.after(0, lambda: self.m1_progress_var.set(v))

    def _m1_set_summary(self, text: str):
        self.root.after(0, lambda: self.m1_summary_var.set(text))

    def _m1_collect_files(self, folder: str) -> List[str]:
        files = []
        if self.recursive_search_var.get():
            for dp, _, fn in os.walk(folder):
                for f in fn:
                    if f.lower().endswith(('.xls', '.xlsx')) and not f.startswith('~$'):
                        files.append(os.path.join(dp, f))
        else:
            for f in os.listdir(folder):
                if f.lower().endswith(('.xls', '.xlsx')) and not f.startswith('~$'):
                    files.append(os.path.join(folder, f))
        return sorted(files)

    def _m1_run(self):
        folder = self.input_dir_var.get().strip()
        if not folder or not os.path.isdir(folder):
            messagebox.showwarning("Папка не найдена", "Укажите существующую папку с табелями.")
            return
        files = self._m1_collect_files(folder)
        if not files:
            messagebox.showinfo("Нет файлов", "В выбранной папке не найдено .xls/.xlsx файлов.")
            return

        out_fmt = self.m1_format_var.get()
        init = os.path.dirname(folder)
        if out_fmt == "xlsx":
            out_path = filedialog.asksaveasfilename(
                title="Сохранить датасет в Excel", initialdir=init,
                defaultextension=".xlsx",
                filetypes=[("Excel", "*.xlsx")])
        elif out_fmt == "csv":
            out_path = filedialog.asksaveasfilename(
                title="Сохранить датасет в CSV", initialdir=init,
                defaultextension=".csv",
                filetypes=[("CSV", "*.csv")])
        else:
            if not ensure_package('pyarrow'):
                messagebox.showerror("Нет pyarrow", "Для Parquet нужен пакет pyarrow.")
                return
            out_path = filedialog.asksaveasfilename(
                title="Сохранить датасет в Parquet", initialdir=init,
                defaultextension=".parquet",
                filetypes=[("Parquet", "*.parquet")])
        if not out_path:
            return

        self.btn_m1_run.configure(state="disabled")
        self.m1_progress_var.set(0)
        self.m1_log.configure(state="normal")
        self.m1_log.delete("1.0", "end")
        self.m1_log.configure(state="disabled")
        self._m1_log(f"Найдено файлов: {len(files)}")

        p_from = self.m1_period_from_var.get().strip() or None
        p_to = self.m1_period_to_var.get().strip() or None

        threading.Thread(target=self._m1_worker,
                         args=(files, out_path, out_fmt, p_from, p_to),
                         daemon=True).start()

    def _m1_worker(self, files: List[str], out_path: str, out_fmt: str,
                   p_from: Optional[str], p_to: Optional[str]):
        all_daily, all_hours, all_absence = [], [], []
        all_warnings: List[Dict[str, Any]] = []
        loaded, errors = 0, 0
        try:
            for i, fpath in enumerate(files, 1):
                fname = os.path.basename(fpath)
                self._m1_log(f"\n[{i}/{len(files)}] {fname}")
                rec = extract_records_from_excel(fpath, log_func=self._m1_log)
                if rec is None:
                    errors += 1
                    continue
                month_iso = rec['month_iso']
                if p_from and month_iso < p_from:
                    self._m1_log(f"  → пропуск: {month_iso} < {p_from}")
                    self._m1_set_progress(int(i / len(files) * 100))
                    continue
                if p_to and month_iso > p_to:
                    self._m1_log(f"  → пропуск: {month_iso} > {p_to}")
                    self._m1_set_progress(int(i / len(files) * 100))
                    continue
                all_daily.extend(rec['daily'])
                all_hours.extend(rec['hours'])
                all_absence.extend(rec['absence'])
                if rec.get('warnings'):
                    all_warnings.extend(rec['warnings'])
                    self._m1_log(f"  ⚠ Предупреждений: {len(rec['warnings'])}")
                loaded += 1
                self._m1_set_progress(int(i / len(files) * 100))

            self._m1_log("\n" + "=" * 50)
            self._m1_log(f"Обработано: {loaded}, ошибок: {errors}")
            self._m1_log(f"Записей daily: {len(all_daily):,}")
            self._m1_log(f"Предупреждений: {len(all_warnings)}")

            df_daily = pd.DataFrame(all_daily)
            df_hours = pd.DataFrame(all_hours)
            df_absence = pd.DataFrame(all_absence)
            df_warn = pd.DataFrame(all_warnings)

            if out_fmt == "xlsx":
                with pd.ExcelWriter(out_path, engine='openpyxl') as w:
                    df_daily.to_excel(w, sheet_name='Детально по дням', index=False)
                    df_hours.to_excel(w, sheet_name='Итоги часов', index=False)
                    df_absence.to_excel(w, sheet_name='Итоги неявок', index=False)
                    if not df_warn.empty:
                        df_warn.to_excel(w, sheet_name='Предупреждения', index=False)
            elif out_fmt == "csv":
                df_daily.to_csv(out_path, index=False, sep=';', encoding='utf-8-sig')
            else:
                df_daily.to_parquet(out_path, index=False)

            self._m1_log(f"\n✓ Сохранено: {out_path}")
            self._m1_set_summary(
                f"✓ Готово. Обработано: {loaded}, ошибок: {errors}, "
                f"записей: {len(all_daily):,}, предупреждений: {len(all_warnings)}")
            self.root.after(0, lambda: messagebox.showinfo(
                "Готово", f"Датасет сохранён:\n{out_path}"))
        except PermissionError:
            self._m1_log("\n[!] Файл открыт в другой программе. Закройте и повторите.")
            self.root.after(0, lambda: messagebox.showerror(
                "Файл открыт", "Закройте файл в Excel и повторите."))
        except Exception as e:
            self._m1_log(f"\n[!] Ошибка: {e}")
            self.root.after(0, lambda: messagebox.showerror("Ошибка", str(e)))
        finally:
            self.root.after(0, lambda: self.btn_m1_run.configure(state="normal"))

    # ========================================================
    # МАСТЕР 2 — СБОРКА И ОБСЛУЖИВАНИЕ БД
    # ========================================================
    def _build_master2(self):
        tab = self.tab_m2

        paths = ttk.LabelFrame(tab, text="Файл базы данных",
                               style="Card.TLabelframe", padding=12)
        paths.pack(fill="x", pady=(0, 10))
        r1 = ttk.Frame(paths); r1.pack(fill="x", pady=(0, 6))
        ttk.Label(r1, text="Папка с исходными .xls/.xlsx:", width=26).pack(side="left")
        e1 = make_entry(r1, textvariable=self.input_dir_var,
                        font=(self.brand_font, FONT_SIZE_NORMAL),
                        bg=EVRAZ_WHITE, fg=EVRAZ_BLACK,
                        insertbackground=EVRAZ_BLACK, relief="solid", bd=1)
        e1.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(r1, text="Выбрать...", style="Secondary.TButton",
                   command=self._m2_browse_input).pack(side="right")

        r2 = ttk.Frame(paths); r2.pack(fill="x", pady=(0, 6))
        ttk.Label(r2, text="Файл базы SQLite:", width=26).pack(side="left")
        e2 = make_entry(r2, textvariable=self.db_path_var,
                        font=(self.brand_font, FONT_SIZE_NORMAL),
                        bg=EVRAZ_WHITE, fg=EVRAZ_BLACK,
                        insertbackground=EVRAZ_BLACK, relief="solid", bd=1)
        e2.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(r2, text="Создать...", style="Secondary.TButton",
                   command=self._m2_create_db).pack(side="right", padx=(6, 0))
        ttk.Button(r2, text="Открыть...", style="Secondary.TButton",
                   command=self._m2_open_db).pack(side="right")

        r3 = ttk.Frame(paths); r3.pack(fill="x")
        ttk.Checkbutton(r3, text="Перезаписывать существующие месяцы",
                        variable=self.overwrite_var).pack(side="left")
        ttk.Checkbutton(r3, text="Искать во вложенных папках",
                        variable=self.recursive_search_var).pack(side="left", padx=(16, 0))

        ctrl = ttk.Frame(tab); ctrl.pack(fill="x", pady=(0, 8))
        self.btn_m2_load = ttk.Button(ctrl, text="▶ Загрузить .xls/.xlsx в БД",
                                      command=self._m2_start_load)
        self.btn_m2_load.pack(side="left")
        ttk.Button(ctrl, text="VACUUM (оптимизировать БД)", style="Secondary.TButton",
                   command=self._m2_vacuum).pack(side="left", padx=(8, 0))
        ttk.Button(ctrl, text="Удалить выбранный месяц", style="Secondary.TButton",
                   command=self._m2_delete_selected).pack(side="left", padx=(8, 0))
        ttk.Button(ctrl, text="Обновить реестр", style="Secondary.TButton",
                   command=self._m2_refresh_registry).pack(side="left", padx=(8, 0))

        self.m2_progress_var = tk.IntVar(value=0)
        ttk.Progressbar(tab, variable=self.m2_progress_var, maximum=100,
                        style="Evraz.Horizontal.TProgressbar").pack(fill="x", pady=(0, 10))

        reg_frame = ttk.LabelFrame(tab, text="Реестр загруженных периодов",
                                   style="Card.TLabelframe", padding=8)
        reg_frame.pack(fill="both", expand=False, pady=(0, 10))
        reg_border = tk.Frame(reg_frame, bg=EVRAZ_GRAY_200, bd=1, relief="solid")
        reg_border.pack(fill="both", expand=True)
        self.m2_registry_tree = ttk.Treeview(reg_border, show="headings", height=6)
        vsb = ttk.Scrollbar(reg_border, orient="vertical",
                            command=self.m2_registry_tree.yview)
        self.m2_registry_tree.configure(yscrollcommand=vsb.set)
        self.m2_registry_tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        reg_border.rowconfigure(0, weight=1)
        reg_border.columnconfigure(0, weight=1)
        self.m2_registry_tree["columns"] = (
            "month_iso", "source_file", "loaded_at", "rows_count", "checksum")
        for c, w, txt in [
            ("month_iso", 110, "Месяц"),
            ("source_file", 280, "Исходный файл"),
            ("loaded_at", 180, "Дата загрузки"),
            ("rows_count", 110, "Строк"),
            ("checksum", 260, "MD5"),
        ]:
            self.m2_registry_tree.heading(c, text=txt)
            self.m2_registry_tree.column(c, width=w, anchor="w")

        log_frame = ttk.LabelFrame(tab, text="Журнал загрузки",
                                   style="Card.TLabelframe", padding=8)
        log_frame.pack(fill="both", expand=True)
        border = tk.Frame(log_frame, bg=EVRAZ_GRAY_200, bd=1, relief="solid")
        border.pack(fill="both", expand=True)
        self.m2_log = make_text(border, state="disabled",
                                font=(self.brand_font, FONT_SIZE_SMALL),
                                wrap="word", bg=EVRAZ_GRAY_100, fg=EVRAZ_BLACK,
                                borderwidth=0, highlightthickness=0,
                                padx=8, pady=8)
        self.m2_log.pack(fill="both", expand=True)

    def _m2_browse_input(self):
        init = self.input_dir_var.get()
        if not os.path.exists(init):
            init = os.getcwd()
        d = filedialog.askdirectory(title="Выберите папку с табелями", initialdir=init)
        if d:
            self.input_dir_var.set(os.path.normpath(d))

    def _m2_is_valid_sqlite(self, path: str) -> Tuple[bool, str]:
        if not os.path.isfile(path):
            return False, "Файл не существует."
        try:
            size = os.path.getsize(path)
        except OSError as e:
            return False, f"Не удалось получить размер: {e}"
        if size == 0:
            return False, "Файл пустой."
        try:
            with open(path, 'rb') as f:
                header = f.read(16)
        except OSError as e:
            return False, f"Не удалось прочитать: {e}"
        if header == b"SQLite format 3\x00":
            return True, ""
        return False, "Файл не является базой SQLite."

    def _m2_create_db(self):
        init = os.path.dirname(self.db_path_var.get()) or os.getcwd()
        f = filedialog.asksaveasfilename(
            title="Создать новый файл базы SQLite",
            initialdir=init, defaultextension=".db",
            filetypes=[("SQLite DB", "*.db")])
        if not f:
            return
        f = os.path.normpath(f)
        self.db_path_var.set(f)
        if not self._open_db_at(f):
            return
        self._remember_last_db(f)
        self._m2_refresh_registry()
        self._refresh_stats()
        self._update_status_db()
        messagebox.showinfo("База создана", f"Создана новая база:\n{f}")

    def _m2_open_db(self):
        init = os.path.dirname(self.db_path_var.get()) or os.getcwd()
        f = filedialog.askopenfilename(
            title="Выберите файл базы SQLite",
            initialdir=init,
            filetypes=[("SQLite DB", "*.db"), ("Все файлы", "*.*")])
        if not f:
            return
        f = os.path.normpath(f)
        ok, reason = self._m2_is_valid_sqlite(f)
        if not ok:
            messagebox.showerror("Некорректный файл",
                                 f"Не удалось открыть:\n{f}\n{reason}")
            return
        self.db_path_var.set(f)
        if not self._open_db_at(f):
            return
        self._remember_last_db(f)
        self._m2_refresh_registry()
        self._refresh_filter_lists()
        self._refresh_stats()
        self._update_status_db()
        self._confirm_db_ready(f)

    def _try_open_db_silent(self, path: str):
        """Тихая попытка открыть последнюю БД при старте."""
        if not os.path.isfile(path):
            return
        ok, _ = self._m2_is_valid_sqlite(path)
        if not ok:
            return
        if self._open_db_at(path):
            self._m2_refresh_registry()
            self._refresh_filter_lists()
            self._refresh_stats()
            self._update_status_db()

    def _remember_last_db(self, path: str):
        self.cfg["last_db"] = path
        save_config(self.cfg)

    def _open_db_at(self, path: str) -> bool:
        if self.db_conn is not None:
            try:
                self.db_conn.close()
            except Exception:
                pass
        try:
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            self.db_conn = open_db(path)
            self.db_path = path
            return True
        except Exception as e:
            self.db_conn = None
            self.db_path = None
            messagebox.showerror("Ошибка БД", f"Не удалось открыть базу:\n{e}")
            return False

    def _confirm_db_ready(self, path: str):
        st = get_db_stats(self.db_conn) or {}
        daily = st.get('daily', 0)
        periods = st.get('periods', 0)
        if daily > 0:
            self._enable_work_tabs(True)
            messagebox.showinfo(
                "База данных открыта",
                f"✓ Файл: {path}\n"
                f"Загружено месяцев: {periods}\n"
                f"Записей daily_attendance: {daily:,}\n\n"
                f"Вкладки «1. Сборка датасета» и «3. Работа с БД» доступны.")
            self.notebook.select(self.tab_m3)
        else:
            self._enable_work_tabs(False)
            messagebox.showinfo(
                "Пустая база данных",
                f"○ База открыта, но пуста:\n{path}\n\n"
                f"Загрузите .xls/.xlsx на этой вкладке.")
            self.notebook.select(self.tab_m2)

    def _m2_refresh_registry(self):
        tree = self.m2_registry_tree
        tree.delete(*tree.get_children())
        if self.db_conn is None:
            return
        rows = get_periods_list(self.db_conn)
        for r in rows:
            tree.insert("", "end", values=(
                r['month_iso'], r['source_file'], r['loaded_at'],
                f"{r['rows_count']:,}", r['checksum']
            ))

    def _m2_delete_selected(self):
        if self.db_conn is None:
            messagebox.showwarning("База не открыта", "Сначала откройте базу.")
            return
        sel = self.m2_registry_tree.selection()
        if not sel:
            messagebox.showinfo("Не выбрано", "Выберите месяц в реестре.")
            return
        month_iso = self.m2_registry_tree.item(sel[0], 'values')[0]
        if not messagebox.askyesno(
                "Подтверждение",
                f"Удалить из базы месяц {month_iso}?\n"
                f"Все записи daily/summary по этому месяцу будут удалены."):
            return
        try:
            delete_period(self.db_conn, month_iso)
            self._m2_refresh_registry()
            self._refresh_filter_lists()
            self._refresh_stats()
            self._update_status_db()
            messagebox.showinfo("Готово", f"Месяц {month_iso} удалён.")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def _m2_vacuum(self):
        if self.db_conn is None:
            messagebox.showwarning("База не открыта", "Сначала откройте базу.")
            return
        if not messagebox.askyesno(
                "VACUUM",
                "Оптимизировать базу данных (VACUUM)?\n"
                "Может занять время на больших БД."):
            return
        try:
            self.db_conn.execute("VACUUM")
            messagebox.showinfo("Готово", "База оптимизирована (VACUUM выполнен).")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def _m2_log(self, msg: str):
        def _do():
            self.m2_log.configure(state="normal")
            self.m2_log.insert("end", msg + "\n")
            self.m2_log.see("end")
            self.m2_log.configure(state="disabled")
        self.root.after(0, _do)

    def _m2_start_load(self):
        if self.db_conn is None:
            messagebox.showwarning("База не открыта",
                                   "Сначала создайте или откройте файл базы SQLite.")
            return
        folder = self.input_dir_var.get().strip()
        if not folder or not os.path.isdir(folder):
            messagebox.showwarning("Папка не найдена", "Укажите существующую папку.")
            return
        files = self._m1_collect_files(folder)
        if not files:
            messagebox.showinfo("Нет файлов", "В папке не найдено .xls/.xlsx.")
            return
        self.btn_m2_load.configure(state="disabled")
        self.m2_progress_var.set(0)
        self.m2_log.configure(state="normal")
        self.m2_log.delete("1.0", "end")
        self.m2_log.configure(state="disabled")
        self._m2_log(f"Найдено файлов: {len(files)}")
        overwrite = bool(self.overwrite_var.get())
        threading.Thread(target=self._m2_worker,
                         args=(files, overwrite), daemon=True).start()

    def _m2_worker(self, files: List[str], overwrite: bool):
        loaded, skipped, errors = 0, 0, 0
        try:
            for i, fpath in enumerate(files, 1):
                fname = os.path.basename(fpath)
                self._m2_log(f"\n[{i}/{len(files)}] {fname}")
                status = load_file_to_db(self.db_conn, fpath,
                                         overwrite=overwrite, log_func=self._m2_log)
                if status == 'loaded':
                    loaded += 1
                    self._m2_log("  + Загружен")
                elif status == 'skipped':
                    skipped += 1
                else:
                    errors += 1
                self.root.after(0, lambda v=int(i / len(files) * 100):
                                self.m2_progress_var.set(v))
            self._m2_log("\n" + "=" * 50)
            self._m2_log(f"ИТОГО: загружено {loaded}, пропущено {skipped}, ошибок {errors}")
            self.root.after(0, self._m2_refresh_registry)
            self.root.after(0, self._refresh_filter_lists)
            self.root.after(0, self._refresh_stats)
            self.root.after(0, self._update_status_db)
            st = get_db_stats(self.db_conn) or {}
            daily = st.get('daily', 0)
            if daily > 0:
                self.root.after(0, lambda: self._enable_work_tabs(True))
            self.root.after(0, lambda: messagebox.showinfo(
                "Загрузка завершена",
                f"Загружено: {loaded}\nПропущено: {skipped}\nОшибок: {errors}"))
        except Exception as e:
            self._m2_log(f"\n[!] Ошибка: {e}")
            self.root.after(0, lambda: messagebox.showerror("Ошибка", str(e)))
        finally:
            self.root.after(0, lambda: self.btn_m2_load.configure(state="normal"))

    # ========================================================
    # МАСТЕР 3 — РАБОТА С БД
    # ========================================================
    def _build_master3(self):
        tab = self.tab_m3
        # Верхний переключатель: Конструктор / SQL
        self.m3_mode_var = tk.StringVar(value="constructor")
        mode_bar = ttk.Frame(tab)
        mode_bar.pack(fill="x", pady=(0, 8))
        ttk.Radiobutton(mode_bar, text="Конструктор срезов",
                        variable=self.m3_mode_var, value="constructor",
                        command=self._m3_switch_mode).pack(side="left", padx=(0, 10))
        ttk.Radiobutton(mode_bar, text="SQL-запросы",
                        variable=self.m3_mode_var, value="sql",
                        command=self._m3_switch_mode).pack(side="left", padx=(0, 10))
        ttk.Button(mode_bar, text="Схема БД для ИИ", style="Secondary.TButton",
                   command=self._m3_show_ai_schema).pack(side="right")

        # Контейнер для двух режимов
        self.m3_container = ttk.Frame(tab)
        self.m3_container.pack(fill="both", expand=True)

        self.m3_constructor_frame = ttk.Frame(self.m3_container)
        self.m3_sql_frame = ttk.Frame(self.m3_container)

        self._build_m3_constructor(self.m3_constructor_frame)
        self._build_m3_sql(self.m3_sql_frame)

        self.m3_constructor_frame.pack(fill="both", expand=True)
        self._m3_switch_mode()

    def _m3_switch_mode(self):
        self.m3_sql_frame.pack_forget()
        self.m3_constructor_frame.pack_forget()
        if self.m3_mode_var.get() == "sql":
            self.m3_sql_frame.pack(fill="both", expand=True)
            if self.sql_text is not None:
                self.sql_text.focus_set()
        else:
            self.m3_constructor_frame.pack(fill="both", expand=True)

    # -------- Конструктор срезов --------
    def _build_m3_constructor(self, parent):
        tab = parent

        filters = ttk.LabelFrame(tab, text="Фильтры",
                                 style="Card.TLabelframe", padding=10)
        filters.pack(fill="x", pady=(0, 8))

        r1 = ttk.Frame(filters); r1.pack(fill="x", pady=(0, 6))
        ttk.Label(r1, text="Период (месяцы):", width=18).pack(side="left")
        make_date_field(r1, self.month_from_var, mode="month").pack(
            side="left", padx=(0, 12))
        ttk.Label(r1, text="по").pack(side="left", padx=(0, 6))
        make_date_field(r1, self.month_to_var, mode="month").pack(
            side="left", padx=(0, 16))
        ttk.Label(r1, text="Точные даты:").pack(side="left")
        make_date_field(r1, self.date_from_var, mode="date").pack(
            side="left", padx=(6, 6))
        ttk.Label(r1, text="по").pack(side="left", padx=(0, 6))
        make_date_field(r1, self.date_to_var, mode="date").pack(
            side="left", padx=(0, 12))

        r2 = ttk.Frame(filters); r2.pack(fill="x", pady=(0, 6))
        ttk.Label(r2, text="ФИО содержит:").pack(side="left")
        make_entry(r2, textvariable=self.name_search_var, width=22,
                   font=(self.brand_font, FONT_SIZE_NORMAL),
                   bg=EVRAZ_WHITE, fg=EVRAZ_BLACK,
                   insertbackground=EVRAZ_BLACK, relief="solid", bd=1).pack(
            side="left", padx=(6, 12))
        ttk.Label(r2, text="Таб. номер:").pack(side="left")
        make_entry(r2, textvariable=self.emp_id_var, width=12,
                   font=(self.brand_font, FONT_SIZE_NORMAL),
                   bg=EVRAZ_WHITE, fg=EVRAZ_BLACK,
                   insertbackground=EVRAZ_BLACK, relief="solid", bd=1).pack(
            side="left")

        r3 = ttk.Frame(filters); r3.pack(fill="x")
        pos_box = ttk.LabelFrame(r3, text="Должности",
                                 style="Card.TLabelframe", padding=6)
        pos_box.pack(side="left", fill="both", expand=True, padx=(0, 6))

        # Живой поиск по должностям
        search_row = tk.Frame(pos_box, bg=EVRAZ_WHITE)
        search_row.pack(fill="x", pady=(0, 4))
        ttk.Label(search_row, text="Поиск:",
                  font=(self.brand_font, FONT_SIZE_SMALL)).pack(side="left")
        self._positions_filter_var.trace_add("write", self._on_positions_filter_change)
        make_entry(search_row, textvariable=self._positions_filter_var,
                   font=(self.brand_font, FONT_SIZE_SMALL),
                   bg=EVRAZ_WHITE, fg=EVRAZ_BLACK,
                   insertbackground=EVRAZ_BLACK, relief="solid", bd=1).pack(
            side="left", fill="x", expand=True, padx=(6, 0))
        ttk.Button(search_row, text="Все", style="Secondary.TButton",
                   command=self._positions_select_all).pack(side="right", padx=(4, 0))
        ttk.Button(search_row, text="Снять", style="Secondary.TButton",
                   command=self._positions_clear_all).pack(side="right")

        plf = tk.Frame(pos_box, bg=EVRAZ_GRAY_200, bd=1, relief="solid")
        plf.pack(fill="both", expand=True)
        self._positions_box = tk.Listbox(
            plf, selectmode="multiple", height=5,
            bg=EVRAZ_WHITE, fg=EVRAZ_BLACK,
            selectbackground=EVRAZ_YELLOW, selectforeground=EVRAZ_BLACK,
            font=(self.brand_font, FONT_SIZE_SMALL),
            borderwidth=0, highlightthickness=0, exportselection=False)
        self._positions_box.pack(fill="both", expand=True, padx=2, pady=2)
        self._positions_full_list: List[str] = []

        code_box = ttk.LabelFrame(r3, text="Коды табеля",
                                  style="Card.TLabelframe", padding=6)
        code_box.pack(side="left", fill="both", expand=True, padx=(6, 0))
        clf = tk.Frame(code_box, bg=EVRAZ_GRAY_200, bd=1, relief="solid")
        clf.pack(fill="both", expand=True)
        self._codes_box = tk.Listbox(
            clf, selectmode="multiple", height=6,
            bg=EVRAZ_WHITE, fg=EVRAZ_BLACK,
            selectbackground=EVRAZ_YELLOW, selectforeground=EVRAZ_BLACK,
            font=(self.brand_font, FONT_SIZE_SMALL),
            borderwidth=0, highlightthickness=0, exportselection=False)
        self._codes_box.pack(fill="both", expand=True, padx=2, pady=2)

        grp = ttk.LabelFrame(tab, text="Режим отображения",
                             style="Card.TLabelframe", padding=8)
        grp.pack(fill="x", pady=(0, 8))
        g1 = ttk.Frame(grp); g1.pack(fill="x")
        modes = [
            ('detailed', 'Детально по дням'),
            ('by_employee', 'Сводка по сотрудникам'),
            ('by_position_month', 'По должностям и месяцам'),
            ('by_month', 'По месяцам'),
            ('by_code', 'По кодам'),
            ('summary_hours', 'Итоги часов'),
            ('summary_absence', 'Итоги неявок'),
        ]
        for val, label in modes:
            ttk.Radiobutton(g1, text=label, value=val,
                            variable=self.grouping_var).pack(side="left", padx=(0, 8))

        act = ttk.Frame(tab); act.pack(fill="x", pady=(0, 8))
        ttk.Button(act, text="Обновить списки", style="Secondary.TButton",
                   command=self._refresh_filter_lists).pack(side="left", padx=(0, 6))
        ttk.Button(act, text="▶ Выполнить запрос",
                   command=self._m3_run_query).pack(side="left", padx=(0, 6))
        ttk.Button(act, text="Очистить фильтры", style="Secondary.TButton",
                   command=self._m3_clear_filters).pack(side="left", padx=(0, 6))
        self.btn_m3_export_xlsx = ttk.Button(
            act, text="Excel", style="Secondary.TButton",
            command=self._m3_export_excel, state="disabled")
        self.btn_m3_export_xlsx.pack(side="right")
        self.btn_m3_export_csv = ttk.Button(
            act, text="CSV", style="Secondary.TButton",
            command=self._m3_export_csv, state="disabled")
        self.btn_m3_export_csv.pack(side="right", padx=(0, 6))

        self.m3_query_summary_var = tk.StringVar(
            value="Выполните запрос, чтобы увидеть результат.")
        ttk.Label(tab, textvariable=self.m3_query_summary_var,
                  font=(self.brand_font, FONT_SIZE_SMALL),
                  foreground=EVRAZ_GRAY_600).pack(anchor="w", pady=(0, 4))

        preview_frame = tk.Frame(tab, bg=EVRAZ_GRAY_200, bd=1, relief="solid")
        preview_frame.pack(fill="both", expand=True)
        self.m3_tree = ttk.Treeview(preview_frame, show="headings")
        vsb = ttk.Scrollbar(preview_frame, orient="vertical", command=self.m3_tree.yview)
        hsb = ttk.Scrollbar(preview_frame, orient="horizontal", command=self.m3_tree.xview)
        self.m3_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.m3_tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        preview_frame.rowconfigure(0, weight=1)
        preview_frame.columnconfigure(0, weight=1)

    def _on_positions_filter_change(self, *args):
        if self._positions_box is None:
            return
        q = self._positions_filter_var.get().strip().lower()
        self._positions_box.delete(0, "end")
        for p in self._positions_full_list:
            if not q or q in p.lower():
                self._positions_box.insert("end", p)

    def _positions_select_all(self):
        if self._positions_box is None:
            return
        self._positions_box.selection_set(0, "end")

    def _positions_clear_all(self):
        if self._positions_box is None:
            return
        self._positions_box.selection_clear(0, "end")

    def _m3_clear_filters(self):
        self.month_from_var.set("")
        self.month_to_var.set("")
        self.date_from_var.set("")
        self.date_to_var.set("")
        self.name_search_var.set("")
        self.emp_id_var.set("")
        self._positions_filter_var.set("")
        if self._positions_box:
            self._positions_box.selection_clear(0, "end")
        if self._codes_box:
            self._codes_box.selection_clear(0, "end")

    def _m3_collect_filters(self) -> Dict[str, Any]:
        positions = []
        if self._positions_box:
            for i in self._positions_box.curselection():
                positions.append(self._positions_box.get(i))
        codes = []
        if self._codes_box:
            for i in self._codes_box.curselection():
                codes.append(self._codes_box.get(i))
        return {
            'month_from': self.month_from_var.get().strip() or None,
            'month_to': self.month_to_var.get().strip() or None,
            'date_from': self.date_from_var.get().strip() or None,
            'date_to': self.date_to_var.get().strip() or None,
            'positions': positions or None,
            'codes': codes or None,
            'name_search': self.name_search_var.get().strip() or None,
            'emp_id': self.emp_id_var.get().strip() or None,
        }

    def _m3_run_query(self):
        if self.db_conn is None:
            messagebox.showwarning("База не открыта", "Сначала откройте базу SQLite.")
            return
        filters = self._m3_collect_filters()
        grouping = self.grouping_var.get()
        t0 = time.time()
        try:
            df = run_query_df(self.db_conn, filters, grouping)
        except Exception as e:
            messagebox.showerror("Ошибка запроса", f"Не удалось выполнить:\n{e}")
            return
        elapsed_ms = (time.time() - t0) * 1000
        self._preview_df = df
        self._populate_tree(self.m3_tree, df, limit=500)
        total_rows = len(df)
        self.m3_query_summary_var.set(
            f"Найдено строк: {total_rows:,}. Время: {elapsed_ms:.1f} мс. "
            f"В предпросмотре: {min(500, total_rows):,}.")
        state = "normal" if total_rows > 0 else "disabled"
        self.btn_m3_export_xlsx.configure(state=state)
        self.btn_m3_export_csv.configure(state=state)

    def _m3_export_excel(self):
        if self._preview_df is None or self._preview_df.empty:
            messagebox.showinfo("Нет данных", "Сначала выполните запрос.")
            return
        init = os.path.dirname(self.db_path or os.getcwd())
        f = filedialog.asksaveasfilename(
            title="Сохранить срез в Excel", initialdir=init,
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx")])
        if not f:
            return
        try:
            with pd.ExcelWriter(f, engine='openpyxl') as writer:
                self._preview_df.to_excel(writer, sheet_name='Срез', index=False)
            messagebox.showinfo("Готово", f"Файл сохранён:\n{f}")
        except PermissionError:
            messagebox.showerror("Файл открыт", "Закройте файл в Excel и повторите.")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def _m3_export_csv(self):
        if self._preview_df is None or self._preview_df.empty:
            messagebox.showinfo("Нет данных", "Сначала выполните запрос.")
            return
        init = os.path.dirname(self.db_path or os.getcwd())
        f = filedialog.asksaveasfilename(
            title="Сохранить срез в CSV", initialdir=init,
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")])
        if not f:
            return
        try:
            self._preview_df.to_csv(f, index=False, sep=';', encoding='utf-8-sig')
            messagebox.showinfo("Готово", f"Файл сохранён:\n{f}")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    # -------- SQL-редактор --------
    def _build_m3_sql(self, parent):
        tab = parent

        toolbar1 = ttk.Frame(tab)
        toolbar1.pack(fill="x", pady=(0, 6))
        self.btn_sql_run = ttk.Button(
            toolbar1, text="▶ Выполнить (Ctrl+Enter)", command=self._m3_run_sql)
        self.btn_sql_run.pack(side="left", padx=(0, 6))
        self.btn_sql_cancel = ttk.Button(
            toolbar1, text="⏹ Отменить", style="Secondary.TButton",
            command=self._m3_cancel_sql, state="disabled")
        self.btn_sql_cancel.pack(side="left", padx=(0, 6))
        ttk.Button(toolbar1, text="Форматировать", style="Secondary.TButton",
                   command=self._m3_format_sql).pack(side="left", padx=(0, 6))
        ttk.Button(toolbar1, text="Сохранить как VIEW", style="Secondary.TButton",
                   command=self._m3_save_as_view).pack(side="left", padx=(0, 6))
        ttk.Button(toolbar1, text="Очистить", style="Secondary.TButton",
                   command=self._m3_clear_sql).pack(side="left", padx=(0, 6))

        toolbar2 = ttk.Frame(tab)
        toolbar2.pack(fill="x", pady=(0, 6))
        ttk.Button(toolbar2, text="Открыть .sql", style="Secondary.TButton",
                   command=self._m3_open_sql_file).pack(side="left", padx=(0, 6))
        ttk.Button(toolbar2, text="Сохранить .sql", style="Secondary.TButton",
                   command=self._m3_save_sql_file).pack(side="left", padx=(0, 12))
        ttk.Label(toolbar2, text="Шаблон:",
                  font=(self.brand_font, FONT_SIZE_SMALL),
                  foreground=EVRAZ_GRAY_600).pack(side="left")
        self._template_combo = ttk.Combobox(
            toolbar2, values=list(SQL_TEMPLATES.keys()),
            state="readonly", width=40,
            font=(self.brand_font, FONT_SIZE_SMALL))
        self._template_combo.pack(side="left", padx=(6, 6))
        ttk.Button(toolbar2, text="Вставить", style="Secondary.TButton",
                   command=self._m3_insert_template).pack(side="left")

        toolbar3 = ttk.Frame(tab)
        toolbar3.pack(fill="x", pady=(0, 6))
        ttk.Label(toolbar3, text="История:",
                  font=(self.brand_font, FONT_SIZE_SMALL),
                  foreground=EVRAZ_GRAY_600).pack(side="left")
        self._history_combo = ttk.Combobox(toolbar3, width=70, state="readonly",
                                           font=(self.brand_font, FONT_SIZE_SMALL))
        self._history_combo.pack(side="left", padx=(6, 6))
        ttk.Button(toolbar3, text="Загрузить", style="Secondary.TButton",
                   command=self._m3_load_history).pack(side="left")

        editor_frame = tk.Frame(tab, bg=EVRAZ_GRAY_200, bd=1, relief="solid")
        editor_frame.pack(fill="x", pady=(0, 6))
        self.sql_text = make_text(editor_frame, height=10, undo=True,
                                  font=("Consolas", 11), wrap="none",
                                  bg=EVRAZ_WHITE, fg=EVRAZ_BLACK,
                                  insertbackground=EVRAZ_BLACK,
                                  borderwidth=0, highlightthickness=0,
                                  padx=8, pady=8)
        self.sql_text.pack(fill="both", expand=True, padx=2, pady=2)
        self.sql_text.bind("<Control-Return>", self._m3_on_ctrl_enter)
        self.sql_text.bind("<Control-KP_Enter>", self._m3_on_ctrl_enter)

        self.m3_sql_summary_var = tk.StringVar(
            value="Введите SQL и нажмите «Выполнить» (Ctrl+Enter).")
        ttk.Label(tab, textvariable=self.m3_sql_summary_var,
                  font=(self.brand_font, FONT_SIZE_SMALL),
                  foreground=EVRAZ_GRAY_600).pack(anchor="w", pady=(0, 4))

        preview_frame = tk.Frame(tab, bg=EVRAZ_GRAY_200, bd=1, relief="solid")
        preview_frame.pack(fill="both", expand=True, pady=(0, 6))
        self.sql_tree = ttk.Treeview(preview_frame, show="headings")
        vsb = ttk.Scrollbar(preview_frame, orient="vertical", command=self.sql_tree.yview)
        hsb = ttk.Scrollbar(preview_frame, orient="horizontal", command=self.sql_tree.xview)
        self.sql_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.sql_tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        preview_frame.rowconfigure(0, weight=1)
        preview_frame.columnconfigure(0, weight=1)

        export_bar = ttk.Frame(tab)
        export_bar.pack(fill="x")
        ttk.Label(export_bar, text="Выгрузить:",
                  font=(self.brand_font, FONT_SIZE_SMALL),
                  foreground=EVRAZ_GRAY_600).pack(side="left", padx=(0, 8))
        self.btn_sql_xlsx = ttk.Button(
            export_bar, text="Excel", style="Secondary.TButton",
            command=self._m3_export_sql_xlsx, state="disabled")
        self.btn_sql_xlsx.pack(side="left", padx=(0, 6))
        self.btn_sql_csv = ttk.Button(
            export_bar, text="CSV", style="Secondary.TButton",
            command=self._m3_export_sql_csv, state="disabled")
        self.btn_sql_csv.pack(side="left", padx=(0, 6))
        self.btn_sql_parquet = ttk.Button(
            export_bar, text="Parquet", style="Secondary.TButton",
            command=self._m3_export_sql_parquet, state="disabled")
        self.btn_sql_parquet.pack(side="left", padx=(0, 6))

    def _m3_on_ctrl_enter(self, event=None):
        self._m3_run_sql()
        return "break"

    def _m3_clear_sql(self):
        if self.sql_text is not None:
            self.sql_text.delete("1.0", "end")

    def _m3_format_sql(self):
        if self.sql_text is None:
            return
        raw = self.sql_text.get("1.0", "end-1c")
        if not raw.strip():
            return
        formatted = self._simple_format_sql(raw)
        self.sql_text.delete("1.0", "end")
        self.sql_text.insert("1.0", formatted)

    def _simple_format_sql(self, sql: str) -> str:
        s = sql.strip()
        if not s:
            return s
        multi = ['LEFT OUTER JOIN', 'RIGHT OUTER JOIN', 'FULL OUTER JOIN',
                 'LEFT JOIN', 'RIGHT JOIN', 'INNER JOIN', 'CROSS JOIN', 'UNION ALL',
                 'GROUP BY', 'ORDER BY', 'INSERT INTO', 'DELETE FROM']
        single = ['SELECT', 'FROM', 'WHERE', 'HAVING', 'LIMIT', 'OFFSET',
                  'UNION', 'VALUES', 'UPDATE', 'SET', 'ON', 'JOIN']
        s = re.sub(r'\s+', ' ', s)
        for kw in multi:
            s = re.sub(rf'\s+{re.escape(kw)}\s+', f'\n{kw} ', s, flags=re.IGNORECASE)
        for kw in single:
            s = re.sub(rf'\s+{kw}\s+', f'\n{kw} ', s, flags=re.IGNORECASE)
        lines = [line.strip() for line in s.split('\n') if line.strip()]
        return '\n'.join(lines)

    def _m3_insert_template(self):
        if self._template_combo is None:
            return
        name = self._template_combo.get()
        if not name or name not in SQL_TEMPLATES:
            messagebox.showinfo("Шаблон", "Выберите шаблон из списка.")
            return
        self.sql_text.delete("1.0", "end")
        self.sql_text.insert("1.0", SQL_TEMPLATES[name])

    def _m3_load_history(self):
        idx = self._history_combo.current()
        if idx < 0 or idx >= len(self._sql_history):
            messagebox.showinfo("Не выбрано", "Выберите запрос из списка.")
            return
        self.sql_text.delete("1.0", "end")
        self.sql_text.insert("1.0", self._sql_history[idx])

    def _m3_push_history(self, sql: str):
        if not sql:
            return
        sql_clean = sql.strip()
        if sql_clean in self._sql_history:
            self._sql_history.remove(sql_clean)
        self._sql_history.insert(0, sql_clean)
        if len(self._sql_history) > 15:
            self._sql_history.pop()
        short = []
        for i, s in enumerate(self._sql_history, 1):
            one_line = ' '.join(s.split())
            if len(one_line) > 80:
                one_line = one_line[:77] + '...'
            short.append(f"[{i}] {one_line}")
        self._history_combo['values'] = short

    def _m3_run_sql(self):
        if self.db_conn is None:
            messagebox.showwarning("База не открыта", "Сначала откройте базу SQLite.")
            return
        sql = self.sql_text.get("1.0", "end").strip()
        if not sql:
            messagebox.showinfo("Пустой запрос", "Введите SQL-запрос.")
            return
        self._sql_cancel_flag.clear()
        self.btn_sql_run.configure(state="disabled")
        self.btn_sql_cancel.configure(state="normal")
        self.m3_sql_summary_var.set("Выполняется...")

        def worker():
            try:
                first_word = ""
                try:
                    cleaned = re.sub(r'--[^\n]*', '', sql)
                    cleaned = re.sub(r'/\*.*?\*/', '', cleaned, flags=re.S).strip()
                    first_word = cleaned.split(None, 1)[0].upper() if cleaned else ""
                except Exception:
                    first_word = ""
                is_select_like = first_word in ("SELECT", "WITH", "PRAGMA", "EXPLAIN")

                if self._sql_cancel_flag.is_set():
                    self.root.after(0, lambda: self.m3_sql_summary_var.set("Отменено."))
                    return

                if is_select_like:
                    t0 = time.time()
                    df = pd.read_sql_query(sql, self.db_conn)
                    elapsed_ms = (time.time() - t0) * 1000
                    self._sql_df = df
                    self._sql_last_elapsed_ms = elapsed_ms
                    self.root.after(0, lambda: self._populate_tree(self.sql_tree, df, limit=50))
                    total_rows = len(df)
                    total_cols = len(df.columns)
                    self.root.after(0, lambda: self.m3_sql_summary_var.set(
                        f"Строк: {total_rows:,}. Столбцов: {total_cols}. "
                        f"Время: {elapsed_ms:.1f} мс. "
                        f"В предпросмотре: {min(50, total_rows)}."))
                    state = "normal" if total_rows > 0 else "disabled"
                    self.root.after(0, lambda: [
                        self.btn_sql_xlsx.configure(state=state),
                        self.btn_sql_csv.configure(state=state),
                        self.btn_sql_parquet.configure(state=state),
                    ])
                    self._m3_push_history(sql)
                else:
                    cur = self.db_conn.cursor()
                    cur.executescript(sql)
                    self.db_conn.commit()
                    self.root.after(0, lambda: messagebox.showinfo(
                        "Выполнено", "Запрос выполнен (без возврата данных)."))
                    self.root.after(0, self._refresh_stats)
                    self.root.after(0, self._refresh_filter_lists)
                    self.root.after(0, self._m2_refresh_registry)
                    self.root.after(0, self._update_status_db)
                    self._m3_push_history(sql)
                    self.root.after(0, lambda: self.m3_sql_summary_var.set("Запрос выполнен."))
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("Ошибка SQL", str(e)))
                self.root.after(0, lambda: self.m3_sql_summary_var.set(f"Ошибка: {e}"))
            finally:
                self.root.after(0, lambda: self.btn_sql_run.configure(state="normal"))
                self.root.after(0, lambda: self.btn_sql_cancel.configure(state="disabled"))

        self._sql_worker = threading.Thread(target=worker, daemon=True)
        self._sql_worker.start()

    def _m3_cancel_sql(self):
        self._sql_cancel_flag.set()
        try:
            if self.db_conn is not None:
                # sqlite3 в Python не поддерживает interrupt напрямую из другого потока
                # надёжно — просто ставим флаг; следующий запрос не запустится
                pass
        except Exception:
            pass
        self.m3_sql_summary_var.set("Отмена запрошена...")

    def _m3_save_as_view(self):
        if self.db_conn is None:
            messagebox.showwarning("База не открыта", "Сначала откройте базу SQLite.")
            return
        sql = self.sql_text.get("1.0", "end").strip()
        if not sql:
            messagebox.showinfo("Пустой запрос", "Введите SQL-запрос типа SELECT.")
            return
        cleaned = re.sub(r'--[^\n]*', '', sql)
        cleaned = re.sub(r'/\*.*?\*/', '', cleaned, flags=re.S).strip()
        if not cleaned.upper().startswith(("SELECT", "WITH")):
            messagebox.showwarning("Не SELECT", "В VIEW можно сохранить только SELECT/WITH.")
            return
        view_name = simpledialog.askstring(
            "Имя представления",
            "Введите имя VIEW (латиница, цифры, _):",
            parent=self.root)
        if not view_name:
            return
        if not re.match(r'^[A-Za-z_][A-Za-z0-9_]*$', view_name):
            messagebox.showerror("Неверное имя",
                                 "Имя должно начинаться с буквы/_ и содержать только латиницу/цифры/_.")
            return
        try:
            body = cleaned.rstrip(';').rstrip()
            self.db_conn.execute(f"DROP VIEW IF EXISTS {view_name}")
            self.db_conn.execute(f"CREATE VIEW {view_name} AS {body}")
            self.db_conn.commit()
            messagebox.showinfo(
                "VIEW создан",
                f"Представление '{view_name}' создано.\n"
                f"Теперь можно: SELECT * FROM {view_name} LIMIT 100;")
            self._refresh_stats()
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def _m3_open_sql_file(self):
        init = os.path.dirname(self.db_path or os.getcwd())
        f = filedialog.askopenfilename(
            title="Открыть .sql", initialdir=init,
            filetypes=[("SQL", "*.sql"), ("Все файлы", "*.*")])
        if not f:
            return
        try:
            with open(f, 'r', encoding='utf-8') as fh:
                text = fh.read()
            self.sql_text.delete("1.0", "end")
            self.sql_text.insert("1.0", text)
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def _m3_save_sql_file(self):
        sql = self.sql_text.get("1.0", "end").strip()
        if not sql:
            messagebox.showinfo("Пусто", "Нет текста.")
            return
        init = os.path.dirname(self.db_path or os.getcwd())
        f = filedialog.asksaveasfilename(
            title="Сохранить .sql", initialdir=init,
            defaultextension=".sql",
            filetypes=[("SQL", "*.sql")])
        if not f:
            return
        try:
            with open(f, 'w', encoding='utf-8') as fh:
                fh.write(sql)
            messagebox.showinfo("Готово", f"Сохранено:\n{f}")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def _m3_export_sql_xlsx(self):
        if self._sql_df is None or self._sql_df.empty:
            messagebox.showinfo("Нет данных", "Сначала выполните SQL.")
            return
        init = os.path.dirname(self.db_path or os.getcwd())
        f = filedialog.asksaveasfilename(
            title="Сохранить в Excel", initialdir=init,
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx")])
        if not f:
            return
        try:
            with pd.ExcelWriter(f, engine='openpyxl') as writer:
                self._sql_df.to_excel(writer, sheet_name='Результат', index=False)
            messagebox.showinfo("Готово", f"Сохранено:\n{f}")
        except PermissionError:
            messagebox.showerror("Файл открыт", "Закройте файл в Excel.")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def _m3_export_sql_csv(self):
        if self._sql_df is None or self._sql_df.empty:
            messagebox.showinfo("Нет данных", "Сначала выполните SQL.")
            return
        init = os.path.dirname(self.db_path or os.getcwd())
        f = filedialog.asksaveasfilename(
            title="Сохранить в CSV", initialdir=init,
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")])
        if not f:
            return
        try:
            self._sql_df.to_csv(f, index=False, sep=';', encoding='utf-8-sig')
            messagebox.showinfo("Готово", f"Сохранено:\n{f}")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def _m3_export_sql_parquet(self):
        if self._sql_df is None or self._sql_df.empty:
            messagebox.showinfo("Нет данных", "Сначала выполните SQL.")
            return
        if not ensure_package('pyarrow'):
            messagebox.showerror("Нет pyarrow", "Установите: pip install pyarrow")
            return
        init = os.path.dirname(self.db_path or os.getcwd())
        f = filedialog.asksaveasfilename(
            title="Сохранить в Parquet", initialdir=init,
            defaultextension=".parquet",
            filetypes=[("Parquet", "*.parquet")])
        if not f:
            return
        try:
            self._sql_df.to_parquet(f, index=False)
            messagebox.showinfo("Готово", f"Сохранено:\n{f}")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def _m3_show_ai_schema(self):
        win = tk.Toplevel(self.root)
        win.title("Схема БД для ИИ-помощника")
        win.geometry("820x640")
        win.configure(bg=EVRAZ_WHITE)
        win.transient(self.root)

        header = tk.Frame(win, bg=EVRAZ_WHITE, padx=12, pady=10)
        header.pack(fill="x")
        tk.Label(header, text="Скопируйте этот промпт и вставьте в чат с ИИ — "
                              "он сможет писать точные SQL-запросы к вашей базе.",
                 bg=EVRAZ_WHITE, fg=EVRAZ_BLACK,
                 font=(self.brand_font, FONT_SIZE_NORMAL),
                 wraplength=780, justify="left").pack(anchor="w")

        btns = tk.Frame(win, bg=EVRAZ_WHITE, padx=12)
        btns.pack(fill="x", pady=(0, 8))
        def copy_prompt():
            self.root.clipboard_clear()
            self.root.clipboard_append(AI_PROMPT_SCHEMA)
            messagebox.showinfo("Скопировано", "Промпт в буфере обмена.")
        tk.Button(btns, text="📋 Скопировать промпт", command=copy_prompt,
                  bg=EVRAZ_ORANGE, fg=EVRAZ_WHITE,
                  activebackground=EVRAZ_RED, relief="flat",
                  font=(self.brand_font, FONT_SIZE_NORMAL, "bold"),
                  padx=14, pady=6, cursor="hand2").pack(side="left")
        tk.Button(btns, text="Закрыть", command=win.destroy,
                  bg=EVRAZ_GRAY_200, fg=EVRAZ_BLACK, relief="flat",
                  font=(self.brand_font, FONT_SIZE_NORMAL),
                  padx=14, pady=6, cursor="hand2").pack(side="right")

        border = tk.Frame(win, bg=EVRAZ_GRAY_200, bd=1, relief="solid", padx=10, pady=10)
        border.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        txt = make_text(border, font=("Consolas", 10), wrap="none",
                        bg=EVRAZ_WHITE, fg=EVRAZ_BLACK,
                        insertbackground=EVRAZ_BLACK,
                        borderwidth=0, highlightthickness=0,
                        padx=8, pady=8)
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", AI_PROMPT_SCHEMA)
        txt.configure(state="disabled")

    # ========================================================
    # ОБЩИЕ МЕТОДЫ
    # ========================================================
    def _populate_tree(self, tree: ttk.Treeview, df: pd.DataFrame, limit: int = 500):
        tree.delete(*tree.get_children())
        if df.empty:
            tree["columns"] = ()
            return
        cols = list(df.columns)
        tree["columns"] = cols
        for c in cols:
            tree.heading(c, text=str(c))
            tree.column(c, width=120, anchor="w", stretch=True)
        head = df.head(limit)
        for _, row in head.iterrows():
            vals = []
            for v in row.tolist():
                if v is None or (isinstance(v, float) and pd.isna(v)):
                    vals.append("")
                else:
                    vals.append(str(v))
            tree.insert("", "end", values=vals)

    def _enable_work_tabs(self, enabled: bool):
        state = "normal" if enabled else "disabled"
        if not enabled:
            try:
                current = self.notebook.index(self.notebook.select())
                if current in (0, 2):
                    self.notebook.select(self.tab_m2)
            except Exception:
                pass
        try:
            self.notebook.tab(0, state=state)
            self.notebook.tab(2, state=state)
        except Exception:
            pass

    def _update_status_db(self):
        if self.db_conn is None or not self.db_path:
            self.status_var.set("○ База данных не открыта")
            return
        st = get_db_stats(self.db_conn) or {}
        daily = st.get('daily', 0)
        periods = st.get('periods', 0)
        base = os.path.basename(self.db_path)
        if daily > 0:
            self.status_var.set(
                f"✓ БД: {base}  |  записей: {daily:,}  |  месяцев: {periods}  |  готова")
        else:
            self.status_var.set(
                f"○ БД: {base}  |  пустая  |  загрузите данные на вкладке 2")

    def _refresh_stats(self):
        pass  # Статистика выводится в статус-баре и реестре

    def _refresh_filter_lists(self):
        if self.db_conn is None:
            return
        try:
            positions = [r[0] for r in self.db_conn.execute(
                "SELECT DISTINCT position FROM daily_attendance "
                "WHERE position IS NOT NULL AND position != '' "
                "ORDER BY position COLLATE NOCASE").fetchall()]
            codes_raw = self.db_conn.execute(
                "SELECT code, description FROM code_legend ORDER BY code").fetchall()
            codes_dict = {r[0]: r[1] for r in codes_raw}
            codes_list = [r[0] for r in self.db_conn.execute(
                "SELECT DISTINCT code FROM daily_attendance "
                "WHERE code IS NOT NULL AND code != '' "
                "ORDER BY code").fetchall()]
        except Exception:
            positions, codes_list, codes_dict = [], [], {}

        self._positions_full_list = positions
        self._positions_filter_var.set("")
        self._positions_box.delete(0, "end")
        for p in positions:
            self._positions_box.insert("end", p)

        self._codes_box.delete(0, "end")
        for c in codes_list:
            desc = codes_dict.get(c, '')
            label = f"{c} — {desc}" if desc else c
            self._codes_box.insert("end", label)
            # Сохраняем соответствие label → code
        self._codes_map = {f"{c} — {codes_dict.get(c, '')}" if codes_dict.get(c) else c: c
                           for c in codes_list}

    def _m3_collect_filters(self) -> Dict[str, Any]:
        positions = []
        if self._positions_box:
            for i in self._positions_box.curselection():
                positions.append(self._positions_box.get(i))
        codes = []
        if self._codes_box:
            for i in self._codes_box.curselection():
                label = self._codes_box.get(i)
                code = getattr(self, '_codes_map', {}).get(label, label)
                codes.append(code)
        return {
            'month_from': self.month_from_var.get().strip() or None,
            'month_to': self.month_to_var.get().strip() or None,
            'date_from': self.date_from_var.get().strip() or None,
            'date_to': self.date_to_var.get().strip() or None,
            'positions': positions or None,
            'codes': codes or None,
            'name_search': self.name_search_var.get().strip() or None,
            'emp_id': self.emp_id_var.get().strip() or None,
        }

    def _startup_dialog(self):
        if self.db_conn is None:
            answer = messagebox.askyesno(
                "ЕВРАЗ | Табели v4 — выбор режима",
                "Как начать работу?\n\n"
                "▸ «Да» — работать с готовой базой данных\n"
                "     Откроете .db и перейдёте к срезам/SQL.\n\n"
                "▸ «Нет» — создать/пополнить базу данных\n"
                "     Перейдёте на вкладку «2. Сборка БД».")
            if answer:
                self._m2_open_db()
            else:
                self.notebook.select(self.tab_m2)


# ============================================================
# ТОЧКА ВХОДА
# ============================================================
if __name__ == "__main__":
    root = tk.Tk()
    app = EvrazTabelDBApp(root)
    root.mainloop()