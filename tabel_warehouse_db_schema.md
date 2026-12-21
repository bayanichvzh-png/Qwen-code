# Схема базы данных tabel_warehouse.db (SQLite 3)

## Общие сведения
- СУБД: SQLite 3 (один файл, без сервера)
- Кодировка: UTF-8
- Формат дат: ISO 8601 — `YYYY-MM-DD` (даты), `YYYY-MM` (месяцы)
- Назначение: табели учёта рабочего времени (ЕВРАЗ | Эволюция)
- Основная таблица фактов: `daily_attendance`

## Таблицы

### `periods` — реестр загруженных месяцев
| Колонка | Тип | Описание |
|---|---|---|
| month_iso | TEXT (PK) | Месяц в формате `YYYY-MM`, например `2024-07` |
| loaded_at | TEXT | Дата/время загрузки (ISO) |
| source_file | TEXT | Имя исходного файла `.xls` |
| rows_count | INTEGER | Число записей в `daily_attendance` за этот месяц |
| checksum | TEXT | MD5 исходного файла |

### `daily_attendance` — ежедневные отметки (главная таблица фактов)
| Колонка | Тип | Описание | Пример |
|---|---|---|---|
| id | INTEGER PK | Суррогатный ключ | 12345 |
| emp_id | TEXT | Табельный номер сотрудника | `001234` |
| month_iso | TEXT | Месяц `YYYY-MM` | `2024-07` |
| day | INTEGER | День месяца (1..31) | 15 |
| work_date | TEXT | Полная дата `YYYY-MM-DD` | `2024-07-15` |
| hours | REAL | Отработано часов (0 если неявка) | 8.0 |
| code | TEXT | Код табеля (`Я`, `ОТ`, `Б`, `ДО`, ...); пустая строка = явка без кода | `Я` |
| full_name | TEXT | ФИО сотрудника | `Иванов Иван Иванович` |
| position | TEXT | Должность | `Машинист разливочных машин` |
| grade | TEXT | Разряд / оклад | `5` |

Правила интерпретации:
- `hours > 0` и `code = ''` — явка (числовые часы без буквенного кода).
- `hours = 0` и `code != ''` — неявка (отпуск, больничный, прогул и т.п.).
- `hours > 0` и `code != ''` — комбинированная отметка (например `Я/8`).

### `summary_hours` — месячные итоги по часам (одна строка = сотрудник × месяц)
| Колонка | Тип | Описание |
|---|---|---|
| emp_id | TEXT | Табельный номер |
| month_iso | TEXT | Месяц `YYYY-MM` |
| full_name | TEXT | ФИО |
| position | TEXT | Должность |
| total_shifts | REAL | Всего смен |
| total_hours | REAL | Всего часов |
| overtime | REAL | Сверхурочные |
| weekend_holiday | REAL | Выходные и праздничные |
| night | REAL | Ночные |
| rework | REAL | Переработка |
| evening | REAL | Вечерние |

### `summary_absence` — месячные итоги по неявкам
| Колонка | Тип | Описание |
|---|---|---|
| emp_id | TEXT | Табельный номер |
| month_iso | TEXT | Месяц `YYYY-MM` |
| full_name | TEXT | ФИО |
| position | TEXT | Должность |
| total_absence | REAL | Всего неявок (смен) |
| regular_vacation | REAL | Очередной отпуск |
| study_vacation | REAL | Учебный отпуск |
| maternity_vacation | REAL | Отпуск по родам |
| unpaid_vacation | REAL | Отпуск без сохр. ЗП |
| sick_leave | REAL | Болезнь |
| collective_vacation | REAL | Отпуск по колдоговору |
| donor_days | REAL | Донорские дни |
| weekend_holiday_by_schedule | REAL | Выходные/праздничные по графику |

### `code_legend` — справочник кодов табеля
| Колонка | Тип | Описание |
|---|---|---|
| code | TEXT (PK) | Код (`Я`, `ОТ`, `Б`, `ДО`, ...) |
| description | TEXT | Расшифровка |

## Индексы (уже созданы)
- `daily_attendance(work_date)`, `(code)`, `(emp_id)`, `(position)`, `(month_iso)`
- `summary_hours(month_iso)`, `(emp_id)`
- `summary_absence(month_iso)`, `(emp_id)`

## Связи (логические, без FK)
- `daily_attendance.emp_id` ↔ `summary_hours.emp_id` ↔ `summary_absence.emp_id`
- Связка «сотрудник × месяц»: `(emp_id, month_iso)`
- `daily_attendance.code` ↔ `code_legend.code`
- `daily_attendance.month_iso` ↔ `periods.month_iso`

## Правила формулировки SQL для ИИ-агента
1. Период фильтруй через `month_iso` (`YYYY-MM`) — быстро, индекс есть.
2. Точный диапазон дат — через `work_date` (`YYYY-MM-DD`).
3. Сумма часов: `SUM(hours)`. Число дней явки: `COUNT(*)` с фильтром `code = 'Я' OR code = ''`.
4. Уникальные сотрудники: `COUNT(DISTINCT emp_id)`.
5. Срез по должностям: `position IN ('...')`.
6. Не используй `SELECT *` для больших выгрузок — перечисляй поля явно.
7. Для сводки «сотрудник + часы + неявки» — `JOIN` по `(emp_id, month_iso)`.
8. Округление сумм — `ROUND(x, 2)`.
9. Диалект — SQLite: нет `DATE_TRUNC`, нет `EXTRACT`; используй `substr(month_iso,1,4)` для года, `substr(month_iso,6,2)` для месяца.
10. Названия колонок — латиницей в нижнем регистре, без пробелов.

## Примеры типовых задач → готовый SQL

### 1. Сумма часов по должностям за 2024 год
```sql
SELECT position, ROUND(SUM(hours), 2) AS total_hours
FROM daily_attendance
WHERE month_iso BETWEEN '2024-01' AND '2024-12'
GROUP BY position
ORDER BY total_hours DESC;






---

## 2. Что я предлагаю в качестве 3 форматов выгрузки

| Формат | Когда использовать |
|---|---|
| **CSV (UTF-8-SIG, `;`)** | Универсальный: откроется в Excel без настройки, читается pandas/R/любой BI. Лучший выбор для «скормить» другой системе. |
| **Excel (.xlsx)** | Когда результат смотрят люди: фильтры, формулы, сводные. |
| **Parquet** | Для больших выгрузок и автоматизированной обработки: pandas/Spark/DuckDB/ML. Колоночный, компактный, типизированный. |

---

## 3. Обновлённый скрипт `evraz_tabel_db.py` (три вкладки)

```python
#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
ЕВРАЗ | Эволюция — Унифицированное приложение:
  1. Загрузка табелей (.xls) в локальную базу SQLite (tabel_warehouse.db)
  2. Визуальный конструктор срезов и выгрузка в Excel/CSV
  3. SQL-запросы: редактор с горячими клавишами, предпросмотр, экспорт
"""

import os
import re
import sys
import hashlib
import sqlite3
import threading
import subprocess
import importlib.util
from pathlib import Path
from datetime import datetime
from typing import Optional, Tuple, Dict, List, Any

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
from tkinter import ttk, filedialog, messagebox, scrolledtext, font as tkfont


# ============================================================
# 1. ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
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


# ============================================================
# 2. ИЗВЛЕЧЕНИЕ ЗАПИСЕЙ ИЗ .XLS
# ============================================================
def extract_records_from_xls(file_path: str, log_func=None) -> Optional[Dict[str, Any]]:
    filename = os.path.basename(file_path)
    try:
        xls = pd.ExcelFile(file_path, engine='xlrd')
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
                work_date = f"{month_iso}-{day_num:02d}"
                daily_records.append({
                    'emp_id': emp_id, 'month_iso': month_iso, 'day': day_num,
                    'work_date': work_date, 'hours': hours, 'code': code,
                    'full_name': full_name, 'position': position, 'grade': grade,
                })

        def gv(idx, row=main_row):
            return row.iloc[idx] if idx < len(row) else None

        hours_records.append({
            'emp_id': emp_id, 'month_iso': month_iso,
            'full_name': full_name, 'position': position,
            'total_shifts': safe_float(gv(36)), 'total_hours': safe_float(gv(37)),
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
    }


# ============================================================
# 3. БАЗА ДАННЫХ SQLITE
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


def load_file_to_db(conn: sqlite3.Connection, file_path: str,
                    overwrite: bool = False, log_func=None) -> str:
    records = extract_records_from_xls(file_path, log_func)
    if records is None:
        return 'error'

    month_iso = records['month_iso']
    existing = conn.execute(
        "SELECT 1 FROM periods WHERE month_iso=?", (month_iso,)
    ).fetchone()
    if existing and not overwrite:
        if log_func:
            log_func(f"  -> Пропуск: месяц {month_iso} уже в БД (защита от дублей)")
        return 'skipped'

    try:
        if existing and overwrite:
            conn.execute("DELETE FROM daily_attendance WHERE month_iso=?", (month_iso,))
            conn.execute("DELETE FROM summary_hours WHERE month_iso=?", (month_iso,))
            conn.execute("DELETE FROM summary_absence WHERE month_iso=?", (month_iso,))
            conn.execute("DELETE FROM periods WHERE month_iso=?", (month_iso,))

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
# 4. КОНСТРУКТОР ЗАПРОСОВ
# ============================================================
DAILY_GROUPINGS = {'detailed', 'by_employee', 'by_position_month', 'by_month', 'by_code'}


def build_common_where(filters: Dict[str, Any]) -> Tuple[List[str], List[Any]]:
    clauses, params = [], []
    if filters.get('month_from'):
        clauses.append("month_iso >= ?"); params.append(filters['month_from'])
    if filters.get('month_to'):
        clauses.append("month_iso <= ?"); params.append(filters['month_to'])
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
# 5. GUI-ПРИЛОЖЕНИЕ
# ============================================================
class EvrazTabelDBApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.brand_font = get_brand_font(root)
        self.db_path: Optional[str] = None
        self.db_conn: Optional[sqlite3.Connection] = None

        self.root.title("ЕВРАЗ | Табели: SQLite + конструктор срезов + SQL")
        self.root.geometry("1280x860")
        self.root.minsize(1040, 720)

        self.style = apply_tk_theme(self.root, base_font=self.brand_font)
        self._configure_styles()

        default_dir = r"C:\my_python\tabel" if os.path.exists(r"C:\my_python\tabel") else os.getcwd()
        default_in = os.path.join(default_dir, "input")
        if not os.path.exists(default_in):
            default_in = default_dir
        default_db = os.path.join(default_dir, "tabel_warehouse.db")

        self.input_dir_var = tk.StringVar(value=default_in)
        self.db_path_var = tk.StringVar(value=default_db)
        self.overwrite_var = tk.BooleanVar(value=True)

        # Фильтры конструктора
        self.month_from_var = tk.StringVar()
        self.month_to_var = tk.StringVar()
        self.name_search_var = tk.StringVar()
        self.emp_id_var = tk.StringVar()
        self.grouping_var = tk.StringVar(value='detailed')
        self._positions_box = None
        self._codes_box = None
        self._preview_df: Optional[pd.DataFrame] = None

        # SQL-вкладка
        self._sql_df: Optional[pd.DataFrame] = None
        self._sql_last_query: str = ""
        self.sql_text: Optional[scrolledtext.ScrolledText] = None

        self._build_ui()
        self._open_db_at(self.db_path_var.get())
        self._refresh_filter_lists()
        self._refresh_stats()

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
        main = ttk.Frame(self.root, padding=20)
        main.pack(fill="both", expand=True)

        header = ttk.Frame(main); header.pack(fill="x", pady=(0, 12))
        logo = create_logo_label_tk(header, height=44, bg=EVRAZ_WHITE)
        logo.pack(side="left")
        title_block = ttk.Frame(header); title_block.pack(side="left", padx=(20, 0))
        ttk.Label(title_block, text="Табели: SQLite + конструктор срезов + SQL",
                  font=(self.brand_font, FONT_SIZE_HEADER, "bold"),
                  foreground=EVRAZ_BLACK).pack(anchor="w")
        ttk.Label(title_block,
                  text="Загрузка .xls в SQLite • визуальные срезы • произвольные SQL-запросы",
                  font=(self.brand_font, FONT_SIZE_SMALL),
                  foreground=EVRAZ_GRAY_600).pack(anchor="w")
        brand_art_blocks_tk(header, orientation="horizontal", size=14).pack(
            side="right", anchor="n")
        tk.Frame(main, bg=EVRAZ_GRAY_200, height=1).pack(fill="x", pady=(0, 12))

        self.notebook = ttk.Notebook(main)
        self.notebook.pack(fill="both", expand=True)

        self.tab_load = ttk.Frame(self.notebook, padding=10)
        self.tab_query = ttk.Frame(self.notebook, padding=10)
        self.tab_sql = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(self.tab_load, text="  Загрузка в БД  ")
        self.notebook.add(self.tab_query, text="  Конструктор срезов  ")
        self.notebook.add(self.tab_sql, text="  SQL запросы  ")

        self._build_load_tab()
        self._build_query_tab()
        self._build_sql_tab()

        status = ttk.Frame(main); status.pack(fill="x", pady=(8, 0))
        self.status_var = tk.StringVar(value="Готово")
        ttk.Label(status, textvariable=self.status_var,
                  font=(self.brand_font, FONT_SIZE_SMALL),
                  foreground=EVRAZ_GRAY_600).pack(side="left")

    # --------------------------------------------------------
    # Вкладка 1: Загрузка
    # --------------------------------------------------------
    def _build_load_tab(self):
        tab = self.tab_load
        paths = ttk.LabelFrame(tab, text="Рабочие директории и база данных",
                               style="Card.TLabelframe", padding=12)
        paths.pack(fill="x", pady=(0, 10))

        r1 = ttk.Frame(paths); r1.pack(fill="x", pady=(0, 6))
        ttk.Label(r1, text="Папка с исходными .xls:", width=24).pack(side="left")
        ttk.Entry(r1, textvariable=self.input_dir_var,
                  font=(self.brand_font, FONT_SIZE_NORMAL)).pack(
            side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(r1, text="Выбрать...", style="Secondary.TButton",
                   command=self._browse_input).pack(side="right")

        r2 = ttk.Frame(paths); r2.pack(fill="x")
        ttk.Label(r2, text="Файл базы SQLite:", width=24).pack(side="left")
        ttk.Entry(r2, textvariable=self.db_path_var,
                  font=(self.brand_font, FONT_SIZE_NORMAL)).pack(
            side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(r2, text="Выбрать...", style="Secondary.TButton",
                   command=self._browse_db).pack(side="right")

        ctrl = ttk.Frame(tab); ctrl.pack(fill="x", pady=(0, 8))
        ttk.Checkbutton(ctrl, text="Перезаписывать существующие месяцы",
                        variable=self.overwrite_var).pack(side="left")
        self.btn_load = ttk.Button(ctrl, text="Загрузить .xls в БД",
                                   command=self._start_load)
        self.btn_load.pack(side="right")

        self.load_progress_var = tk.IntVar(value=0)
        ttk.Progressbar(tab, variable=self.load_progress_var, maximum=100,
                        style="Evraz.Horizontal.TProgressbar").pack(fill="x", pady=(0, 10))

        stats = ttk.LabelFrame(tab, text="Содержимое базы данных",
                               style="Card.TLabelframe", padding=10)
        stats.pack(fill="x", pady=(0, 10))
        self.stats_var = tk.StringVar(value="База данных не инициализирована.")
        ttk.Label(stats, textvariable=self.stats_var,
                  font=(self.brand_font, FONT_SIZE_NORMAL),
                  foreground=EVRAZ_BLACK, justify="left").pack(anchor="w")

        log_frame = ttk.LabelFrame(tab, text="Журнал загрузки",
                                   style="Card.TLabelframe", padding=8)
        log_frame.pack(fill="both", expand=True)
        border = tk.Frame(log_frame, bg=EVRAZ_GRAY_200, bd=1, relief="solid")
        border.pack(fill="both", expand=True)
        self.log_text = scrolledtext.ScrolledText(
            border, state="disabled", font=(self.brand_font, FONT_SIZE_SMALL),
            wrap="word", bg=EVRAZ_GRAY_100, fg=EVRAZ_BLACK,
            borderwidth=0, highlightthickness=0, padx=8, pady=8)
        self.log_text.pack(fill="both", expand=True)

    # --------------------------------------------------------
    # Вкладка 2: Конструктор
    # --------------------------------------------------------
    def _build_query_tab(self):
        tab = self.tab_query
        filters = ttk.LabelFrame(tab, text="Фильтры",
                                 style="Card.TLabelframe", padding=10)
        filters.pack(fill="x", pady=(0, 10))

        r1 = ttk.Frame(filters); r1.pack(fill="x", pady=(0, 6))
        ttk.Label(r1, text="Период с (YYYY-MM):", width=20).pack(side="left")
        ttk.Entry(r1, textvariable=self.month_from_var, width=12,
                  font=(self.brand_font, FONT_SIZE_NORMAL)).pack(side="left", padx=(0, 12))
        ttk.Label(r1, text="по (YYYY-MM):").pack(side="left")
        ttk.Entry(r1, textvariable=self.month_to_var, width=12,
                  font=(self.brand_font, FONT_SIZE_NORMAL)).pack(side="left", padx=(0, 12))
        ttk.Label(r1, text="ФИО содержит:").pack(side="left")
        ttk.Entry(r1, textvariable=self.name_search_var, width=20,
                  font=(self.brand_font, FONT_SIZE_NORMAL)).pack(side="left", padx=(0, 12))
        ttk.Label(r1, text="Таб. номер:").pack(side="left")
        ttk.Entry(r1, textvariable=self.emp_id_var, width=10,
                  font=(self.brand_font, FONT_SIZE_NORMAL)).pack(side="left")

        r2 = ttk.Frame(filters); r2.pack(fill="x")
        pos_box = ttk.LabelFrame(r2, text="Должности (множественный выбор)",
                                 style="Card.TLabelframe", padding=6)
        pos_box.pack(side="left", fill="both", expand=True, padx=(0, 6))
        plf = tk.Frame(pos_box, bg=EVRAZ_GRAY_200, bd=1, relief="solid")
        plf.pack(fill="both", expand=True)
        self._positions_box = tk.Listbox(
            plf, selectmode="multiple", height=5,
            bg=EVRAZ_WHITE, fg=EVRAZ_BLACK,
            selectbackground=EVRAZ_YELLOW, selectforeground=EVRAZ_BLACK,
            font=(self.brand_font, FONT_SIZE_SMALL),
            borderwidth=0, highlightthickness=0, exportselection=False)
        self._positions_box.pack(fill="both", expand=True, padx=2, pady=2)

        code_box = ttk.LabelFrame(r2, text="Коды табеля (множественный выбор)",
                                  style="Card.TLabelframe", padding=6)
        code_box.pack(side="left", fill="both", expand=True, padx=(6, 0))
        clf = tk.Frame(code_box, bg=EVRAZ_GRAY_200, bd=1, relief="solid")
        clf.pack(fill="both", expand=True)
        self._codes_box = tk.Listbox(
            clf, selectmode="multiple", height=5,
            bg=EVRAZ_WHITE, fg=EVRAZ_BLACK,
            selectbackground=EVRAZ_YELLOW, selectforeground=EVRAZ_BLACK,
            font=(self.brand_font, FONT_SIZE_SMALL),
            borderwidth=0, highlightthickness=0, exportselection=False)
        self._codes_box.pack(fill="both", expand=True, padx=2, pady=2)

        grp = ttk.LabelFrame(tab, text="Режим отображения",
                             style="Card.TLabelframe", padding=10)
        grp.pack(fill="x", pady=(0, 10))
        g1 = ttk.Frame(grp); g1.pack(fill="x")
        modes = [
            ('detailed', 'Детально по дням'),
            ('by_employee', 'Сводка по сотрудникам'),
            ('by_position_month', 'Сводка по должностям и месяцам'),
            ('by_month', 'Сводка по месяцам'),
            ('by_code', 'Сводка по кодам'),
            ('summary_hours', 'Итоги часов (SummaryHours)'),
            ('summary_absence', 'Итоги неявок (SummaryAbsence)'),
        ]
        for val, label in modes:
            ttk.Radiobutton(g1, text=label, value=val,
                            variable=self.grouping_var).pack(side="left", padx=(0, 10))

        act = ttk.Frame(tab); act.pack(fill="x", pady=(0, 10))
        ttk.Button(act, text="Обновить списки фильтров",
                   style="Secondary.TButton",
                   command=self._refresh_filter_lists).pack(side="left", padx=(0, 8))
        ttk.Button(act, text="Выполнить запрос",
                   command=self._run_query).pack(side="left", padx=(0, 8))
        ttk.Button(act, text="Очистить фильтры",
                   style="Secondary.TButton",
                   command=self._clear_filters).pack(side="left", padx=(0, 8))
        self.btn_export = ttk.Button(act, text="Выгрузить в Excel...",
                                     style="Secondary.TButton",
                                     command=self._export_excel, state="disabled")
        self.btn_export.pack(side="right")
        self.btn_export_csv = ttk.Button(act, text="Выгрузить в CSV...",
                                         style="Secondary.TButton",
                                         command=self._export_csv, state="disabled")
        self.btn_export_csv.pack(side="right", padx=(0, 8))

        self.query_summary_var = tk.StringVar(
            value="Выполните запрос, чтобы увидеть количество строк.")
        ttk.Label(tab, textvariable=self.query_summary_var,
                  font=(self.brand_font, FONT_SIZE_SMALL),
                  foreground=EVRAZ_GRAY_600).pack(anchor="w", pady=(0, 6))

        preview_frame = tk.Frame(tab, bg=EVRAZ_GRAY_200, bd=1, relief="solid")
        preview_frame.pack(fill="both", expand=True)

        self.tree = ttk.Treeview(preview_frame, show="headings")
        vsb = ttk.Scrollbar(preview_frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(preview_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        preview_frame.rowconfigure(0, weight=1)
        preview_frame.columnconfigure(0, weight=1)

    # --------------------------------------------------------
    # Вкладка 3: SQL
    # --------------------------------------------------------
    def _build_sql_tab(self):
        tab = self.tab_sql

        # Панель инструментов
        toolbar = ttk.Frame(tab)
        toolbar.pack(fill="x", pady=(0, 8))

        self.btn_sql_run = ttk.Button(
            toolbar, text="▶ Выполнить (Ctrl+Enter)", command=self._run_sql)
        self.btn_sql_run.pack(side="left", padx=(0, 8))

        ttk.Button(toolbar, text="Открыть .sql",
                   style="Secondary.TButton",
                   command=self._open_sql_file).pack(side="left", padx=(0, 6))
        ttk.Button(toolbar, text="Сохранить .sql",
                   style="Secondary.TButton",
                   command=self._save_sql_file).pack(side="left", padx=(0, 6))
        ttk.Button(toolbar, text="Очистить",
                   style="Secondary.TButton",
                   command=self._clear_sql).pack(side="left", padx=(0, 6))

        ttk.Label(toolbar,
                  text="  Подсказка: ПКМ — контекстное меню; Ctrl+C/V/X/A работают и на русской раскладке",
                  font=(self.brand_font, FONT_SIZE_SMALL),
                  foreground=EVRAZ_GRAY_600).pack(side="right")

        # Редактор SQL
        editor_frame = tk.Frame(tab, bg=EVRAZ_GRAY_200, bd=1, relief="solid")
        editor_frame.pack(fill="x", pady=(0, 8))

        self.sql_text = scrolledtext.ScrolledText(
            editor_frame, height=12, undo=True,
            font=("Consolas", 11),
            wrap="none",
            bg=EVRAZ_WHITE, fg=EVRAZ_BLACK,
            borderwidth=0, highlightthickness=0,
            padx=8, pady=8)
        self.sql_text.pack(fill="both", expand=True, padx=2, pady=2)

        # Контекстное меню
        self._sql_menu = tk.Menu(self.sql_text, tearoff=0,
                                 bg=EVRAZ_WHITE, fg=EVRAZ_BLACK,
                                 activebackground=EVRAZ_YELLOW,
                                 activeforeground=EVRAZ_BLACK)
        self._sql_menu.add_command(label="Вырезать",
                                   command=lambda: self._cut_sql(), accelerator="Ctrl+X / Ctrl+Ч")
        self._sql_menu.add_command(label="Копировать",
                                   command=lambda: self._copy_sql(), accelerator="Ctrl+C / Ctrl+С")
        self._sql_menu.add_command(label="Вставить",
                                   command=lambda: self._paste_sql(), accelerator="Ctrl+V / Ctrl+М")
        self._sql_menu.add_separator()
        self._sql_menu.add_command(label="Выделить всё",
                                   command=lambda: self._select_all_sql(), accelerator="Ctrl+A / Ctrl+Ф")
        self._sql_menu.add_command(label="Очистить",
                                   command=self._clear_sql)
        self._sql_menu.add_separator()
        self._sql_menu.add_command(label="Выполнить",
                                   command=self._run_sql, accelerator="Ctrl+Enter")
        self.sql_text.bind("<Button-3>", self._show_sql_menu)

        # Горячие клавиши: латиница (родные для Tk) + кириллица
        self._bind_sql_hotkeys()

        # Разделитель
        tk.Frame(tab, bg=EVRAZ_GRAY_200, height=1).pack(fill="x", pady=(0, 8))

        # Сводка результата
        self.sql_summary_var = tk.StringVar(
            value="Введите SQL-запрос и нажмите «Выполнить» (Ctrl+Enter).")
        ttk.Label(tab, textvariable=self.sql_summary_var,
                  font=(self.brand_font, FONT_SIZE_SMALL),
                  foreground=EVRAZ_GRAY_600).pack(anchor="w", pady=(0, 6))

        # Предпросмотр (первые 50 строк)
        preview_frame = tk.Frame(tab, bg=EVRAZ_GRAY_200, bd=1, relief="solid")
        preview_frame.pack(fill="both", expand=True, pady=(0, 8))

        self.sql_tree = ttk.Treeview(preview_frame, show="headings")
        vsb = ttk.Scrollbar(preview_frame, orient="vertical", command=self.sql_tree.yview)
        hsb = ttk.Scrollbar(preview_frame, orient="horizontal", command=self.sql_tree.xview)
        self.sql_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.sql_tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        preview_frame.rowconfigure(0, weight=1)
        preview_frame.columnconfigure(0, weight=1)

        # Панель экспорта
        export_bar = ttk.Frame(tab)
        export_bar.pack(fill="x")
        ttk.Label(export_bar, text="Выгрузить результат:",
                  font=(self.brand_font, FONT_SIZE_SMALL),
                  foreground=EVRAZ_GRAY_600).pack(side="left", padx=(0, 8))

        self.btn_sql_xlsx = ttk.Button(
            export_bar, text="Excel (.xlsx)", style="Secondary.TButton",
            command=self._export_sql_xlsx, state="disabled")
        self.btn_sql_xlsx.pack(side="left", padx=(0, 6))

        self.btn_sql_csv = ttk.Button(
            export_bar, text="CSV (UTF-8-SIG, ;)", style="Secondary.TButton",
            command=self._export_sql_csv, state="disabled")
        self.btn_sql_csv.pack(side="left", padx=(0, 6))

        self.btn_sql_parquet = ttk.Button(
            export_bar, text="Parquet (.parquet)", style="Secondary.TButton",
            command=self._export_sql_parquet, state="disabled")
        self.btn_sql_parquet.pack(side="left", padx=(0, 6))

    # --------------------------------------------------------
    # Горячие клавиши и контекстное меню SQL-редактора
    # --------------------------------------------------------
    def _bind_sql_hotkeys(self):
        w = self.sql_text
        # --- Латинская раскладка (родные бинды Tk, но переопределим для надёжности)
        w.bind("<Control-c>", lambda e: self._copy_sql())
        w.bind("<Control-C>", lambda e: self._copy_sql())
        w.bind("<Control-v>", lambda e: self._paste_sql())
        w.bind("<Control-V>", lambda e: self._paste_sql())
        w.bind("<Control-x>", lambda e: self._cut_sql())
        w.bind("<Control-X>", lambda e: self._cut_sql())
        w.bind("<Control-a>", lambda e: self._select_all_sql())
        w.bind("<Control-A>", lambda e: self._select_all_sql())
        w.bind("<Control-z>", lambda e: self._undo_sql())
        w.bind("<Control-Z>", lambda e: self._undo_sql())
        w.bind("<Control-y>", lambda e: self._redo_sql())
        w.bind("<Control-Y>", lambda e: self._redo_sql())

        # --- Кириллическая раскладка (Windows keysyms)
        # Ctrl+С (Cyrillic_es) → копировать
        w.bind("<Control-Cyrillic_es>", lambda e: self._copy_sql())
        w.bind("<Control-Cyrillic_ES>", lambda e: self._copy_sql())
        # Ctrl+М (Cyrillic_em) → вставить
        w.bind("<Control-Cyrillic_em>", lambda e: self._paste_sql())
        w.bind("<Control-Cyrillic_EM>", lambda e: self._paste_sql())
        # Ctrl+Ч (Cyrillic_che) → вырезать
        w.bind("<Control-Cyrillic_che>", lambda e: self._cut_sql())
        w.bind("<Control-Cyrillic_CHE>", lambda e: self._cut_sql())
        # Ctrl+Ф (Cyrillic_ef) → выделить всё
        w.bind("<Control-Cyrillic_ef>", lambda e: self._select_all_sql())
        w.bind("<Control-Cyrillic_EF>", lambda e: self._select_all_sql())
        # Ctrl+Я (Cyrillic_ya) → отменить
        w.bind("<Control-Cyrillic_ya>", lambda e: self._undo_sql())
        w.bind("<Control-Cyrillic_YA>", lambda e: self._undo_sql())
        # Ctrl+Н (Cyrillic_en) → повторить
        w.bind("<Control-Cyrillic_en>", lambda e: self._redo_sql())
        w.bind("<Control-Cyrillic_EN>", lambda e: self._redo_sql())

        # --- Ctrl+Enter → выполнить
        w.bind("<Control-Return>", self._on_ctrl_enter)
        w.bind("<Control-KP_Enter>", self._on_ctrl_enter)

    def _on_ctrl_enter(self, event=None):
        self._run_sql()
        return "break"

    def _show_sql_menu(self, event):
        try:
            self._sql_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self._sql_menu.grab_release()

    def _copy_sql(self, event=None):
        try:
            text = self.sql_text.get("sel.first", "sel.last")
            if text:
                self.root.clipboard_clear()
                self.root.clipboard_append(text)
        except tk.TclError:
            pass
        return "break"

    def _paste_sql(self, event=None):
        try:
            text = self.root.clipboard_get()
        except tk.TclError:
            return "break"
        try:
            if self.sql_text.tag_ranges("sel"):
                self.sql_text.delete("sel.first", "sel.last")
            self.sql_text.insert("insert", text)
        except tk.TclError:
            pass
        return "break"

    def _cut_sql(self, event=None):
        try:
            text = self.sql_text.get("sel.first", "sel.last")
            if text:
                self.root.clipboard_clear()
                self.root.clipboard_append(text)
                self.sql_text.delete("sel.first", "sel.last")
        except tk.TclError:
            pass
        return "break"

    def _select_all_sql(self, event=None):
        self.sql_text.tag_add("sel", "1.0", "end-1c")
        self.sql_text.mark_set("insert", "1.0")
        return "break"

    def _undo_sql(self, event=None):
        try:
            self.sql_text.edit_undo()
        except tk.TclError:
            pass
        return "break"

    def _redo_sql(self, event=None):
        try:
            self.sql_text.edit_redo()
        except tk.TclError:
            pass
        return "break"

    def _clear_sql(self):
        self.sql_text.delete("1.0", "end")

    # --------------------------------------------------------
    # Работа с БД
    # --------------------------------------------------------
    def _browse_input(self):
        init = self.input_dir_var.get()
        if not os.path.exists(init):
            init = os.getcwd()
        d = filedialog.askdirectory(title="Выберите папку с .xls", initialdir=init)
        if d:
            self.input_dir_var.set(os.path.normpath(d))

    def _browse_db(self):
        init = os.path.dirname(self.db_path_var.get()) or os.getcwd()
        f = filedialog.asksaveasfilename(
            title="Выберите файл базы SQLite",
            initialdir=init, defaultextension=".db",
            filetypes=[("SQLite DB", "*.db"), ("Все файлы", "*.*")])
        if f:
            self.db_path_var.set(os.path.normpath(f))
            self._open_db_at(self.db_path_var.get())
            self._refresh_filter_lists()
            self._refresh_stats()

    def _open_db_at(self, path: str):
        if self.db_conn is not None:
            try:
                self.db_conn.close()
            except Exception:
                pass
        try:
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            self.db_conn = open_db(path)
            self.db_path = path
        except Exception as e:
            self.db_conn = None
            self.db_path = None
            messagebox.showerror("Ошибка БД", f"Не удалось открыть базу:\n{e}")

    def _refresh_stats(self):
        if self.db_conn is None:
            self.stats_var.set("База данных не инициализирована.")
            return
        st = get_db_stats(self.db_conn)
        if not st:
            self.stats_var.set("Статистика недоступна.")
            return
        period_range = ""
        if st.get('date_min') and st.get('date_max'):
            period_range = f"  Период: {st['date_min']} ... {st['date_max']}"
        self.stats_var.set(
            f"Файл БД: {self.db_path}\n"
            f"Загружено периодов (месяцев): {st['periods']}{period_range}\n"
            f"Записей daily_attendance: {st['daily']:,}\n"
            f"Записей summary_hours: {st['hours']:,}\n"
            f"Записей summary_absence: {st['absences']:,}"
        )

    def _refresh_filter_lists(self):
        if self.db_conn is None:
            return
        try:
            positions = [r[0] for r in self.db_conn.execute(
                "SELECT DISTINCT position FROM daily_attendance "
                "WHERE position IS NOT NULL AND position != '' "
                "ORDER BY position COLLATE NOCASE").fetchall()]
            codes = [r[0] for r in self.db_conn.execute(
                "SELECT DISTINCT code FROM daily_attendance "
                "WHERE code IS NOT NULL AND code != '' "
                "ORDER BY code").fetchall()]
        except Exception:
            positions, codes = [], []
        self._positions_box.delete(0, "end")
        for p in positions:
            self._positions_box.insert("end", p)
        self._codes_box.delete(0, "end")
        for c in codes:
            self._codes_box.insert("end", c)

    def _clear_filters(self):
        self.month_from_var.set("")
        self.month_to_var.set("")
        self.name_search_var.set("")
        self.emp_id_var.set("")
        if self._positions_box:
            self._positions_box.selection_clear(0, "end")
        if self._codes_box:
            self._codes_box.selection_clear(0, "end")

    def _collect_filters(self) -> Dict[str, Any]:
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
            'positions': positions or None,
            'codes': codes or None,
            'name_search': self.name_search_var.get().strip() or None,
            'emp_id': self.emp_id_var.get().strip() or None,
        }

    # --------------------------------------------------------
    # Загрузка .xls
    # --------------------------------------------------------
    def _log(self, msg: str):
        def _do():
            self.log_text.configure(state="normal")
            self.log_text.insert("end", msg + "\n")
            self.log_text.see("end")
            self.log_text.configure(state="disabled")
        self.root.after(0, _do)

    def _set_load_progress(self, v: int):
        self.root.after(0, lambda: self.load_progress_var.set(v))

    def _start_load(self):
        if self.db_conn is None:
            messagebox.showwarning("База не открыта", "Сначала выберите файл базы SQLite.")
            return
        folder = self.input_dir_var.get().strip()
        if not folder or not os.path.isdir(folder):
            messagebox.showwarning("Папка не найдена", "Укажите существующую папку с .xls.")
            return
        files = sorted(f for f in os.listdir(folder)
                       if f.lower().endswith('.xls') and not f.startswith('~$'))
        if not files:
            messagebox.showinfo("Нет файлов", "В выбранной папке не найдено .xls файлов.")
            return

        self.btn_load.configure(state="disabled")
        self.load_progress_var.set(0)
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")
        self._log(f"Найдено .xls файлов: {len(files)}")

        overwrite = bool(self.overwrite_var.get())
        threading.Thread(
            target=self._load_worker,
            args=(folder, files, overwrite), daemon=True).start()

    def _load_worker(self, folder: str, files: List[str], overwrite: bool):
        loaded, skipped, errors = 0, 0, 0
        try:
            for i, fname in enumerate(files, 1):
                fpath = os.path.join(folder, fname)
                self._log(f"\n[{i}/{len(files)}] {fname}")
                status = load_file_to_db(self.db_conn, fpath,
                                         overwrite=overwrite, log_func=self._log)
                if status == 'loaded':
                    loaded += 1; self._log("  + Загружен")
                elif status == 'skipped':
                    skipped += 1
                else:
                    errors += 1
                self._set_load_progress(int(i / len(files) * 100))

            self._log("\n" + "=" * 50)
            self._log(f"ИТОГО: загружено {loaded}, пропущено {skipped}, ошибок {errors}")
            self.root.after(0, self._refresh_stats)
            self.root.after(0, self._refresh_filter_lists)
            self.root.after(0, lambda: messagebox.showinfo(
                "Загрузка завершена",
                f"Загружено: {loaded}\nПропущено (дубли): {skipped}\nОшибок: {errors}"))
        except Exception as e:
            self._log(f"\n[!] Непредвиденная ошибка: {e}")
            self.root.after(0, lambda: messagebox.showerror("Ошибка", str(e)))
        finally:
            self.root.after(0, lambda: self.btn_load.configure(state="normal"))

    # --------------------------------------------------------
    # Конструктор: запрос
    # --------------------------------------------------------
    def _run_query(self):
        if self.db_conn is None:
            messagebox.showwarning("База не открыта", "Сначала откройте базу SQLite.")
            return
        filters = self._collect_filters()
        grouping = self.grouping_var.get()
        try:
            df = run_query_df(self.db_conn, filters, grouping)
        except Exception as e:
            messagebox.showerror("Ошибка запроса", f"Не удалось выполнить запрос:\n{e}")
            return
        self._preview_df = df
        self._populate_tree(self.tree, df)
        total_rows = len(df)
        self.query_summary_var.set(
            f"Найдено строк: {total_rows:,}. "
            f"Показаны первые {min(500, total_rows):,} в предпросмотре.")
        state = "normal" if total_rows > 0 else "disabled"
        self.btn_export.configure(state=state)
        self.btn_export_csv.configure(state=state)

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

    # --------------------------------------------------------
    # Экспорт из конструктора
    # --------------------------------------------------------
    def _export_excel(self):
        if self._preview_df is None or self._preview_df.empty:
            messagebox.showinfo("Нет данных", "Сначала выполните запрос.")
            return
        init = os.path.dirname(self.db_path or os.getcwd())
        f = filedialog.asksaveasfilename(
            title="Сохранить срез в Excel", initialdir=init,
            defaultextension=".xlsx",
            filetypes=[("Excel (*.xlsx)", "*.xlsx")])
        if not f:
            return
        try:
            with pd.ExcelWriter(f, engine='openpyxl') as writer:
                self._preview_df.to_excel(writer, sheet_name='Срез', index=False)
            messagebox.showinfo("Готово", f"Файл сохранён:\n{f}")
        except PermissionError:
            messagebox.showerror("Файл открыт", "Закройте файл в Excel и повторите.")
        except Exception as e:
            messagebox.showerror("Ошибка экспорта", str(e))

    def _export_csv(self):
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
            messagebox.showerror("Ошибка экспорта", str(e))

    # --------------------------------------------------------
    # SQL-вкладка: выполнение
    # --------------------------------------------------------
    def _run_sql(self):
        if self.db_conn is None:
            messagebox.showwarning("База не открыта", "Сначала откройте базу SQLite.")
            return
        sql = self.sql_text.get("1.0", "end").strip()
        if not sql:
            messagebox.showinfo("Пустой запрос", "Введите SQL-запрос.")
            return

        self._sql_last_query = sql
        first_word = ""
        try:
            # первое "слово" запроса, игнорируя комментарии
            cleaned = re.sub(r'--[^\n]*', '', sql)
            cleaned = re.sub(r'/\*.*?\*/', '', cleaned, flags=re.S).strip()
            first_word = cleaned.split(None, 1)[0].upper() if cleaned else ""
        except Exception:
            first_word = ""

        is_select_like = first_word in ("SELECT", "WITH", "PRAGMA", "EXPLAIN")

        if is_select_like:
            try:
                df = pd.read_sql_query(sql, self.db_conn)
            except Exception as e:
                messagebox.showerror("Ошибка SQL", str(e))
                return
            self._sql_df = df
            self._populate_tree(self.sql_tree, df, limit=50)
            total_rows = len(df)
            total_cols = len(df.columns)
            self.sql_summary_var.set(
                f"Строк в полном результате: {total_rows:,}. Столбцов: {total_cols}. "
                f"В предпросмотре показаны первые {min(50, total_rows)} строк.")
            state = "normal" if total_rows > 0 else "disabled"
            self.btn_sql_xlsx.configure(state=state)
            self.btn_sql_csv.configure(state=state)
            self.btn_sql_parquet.configure(state=state)
        else:
            # DDL/DML
            try:
                cur = self.db_conn.cursor()
                cur.executescript(sql)
                self.db_conn.commit()
                messagebox.showinfo("Выполнено", "Запрос выполнен (без возврата данных).")
                self._refresh_stats()
                self._refresh_filter_lists()
            except Exception as e:
                messagebox.showerror("Ошибка SQL", str(e))

    # --------------------------------------------------------
    # SQL-вкладка: файлы
    # --------------------------------------------------------
    def _open_sql_file(self):
        init = os.path.dirname(self.db_path or os.getcwd())
        f = filedialog.askopenfilename(
            title="Открыть .sql файл", initialdir=init,
            filetypes=[("SQL файлы", "*.sql"), ("Все файлы", "*.*")])
        if not f:
            return
        try:
            with open(f, 'r', encoding='utf-8') as fh:
                text = fh.read()
            self.sql_text.delete("1.0", "end")
            self.sql_text.insert("1.0", text)
        except Exception as e:
            messagebox.showerror("Ошибка открытия", str(e))

    def _save_sql_file(self):
        sql = self.sql_text.get("1.0", "end").strip()
        if not sql:
            messagebox.showinfo("Пусто", "Нет текста для сохранения.")
            return
        init = os.path.dirname(self.db_path or os.getcwd())
        f = filedialog.asksaveasfilename(
            title="Сохранить .sql файл", initialdir=init,
            defaultextension=".sql",
            filetypes=[("SQL файлы", "*.sql")])
        if not f:
            return
        try:
            with open(f, 'w', encoding='utf-8') as fh:
                fh.write(sql)
            messagebox.showinfo("Готово", f"Файл сохранён:\n{f}")
        except Exception as e:
            messagebox.showerror("Ошибка сохранения", str(e))

    # --------------------------------------------------------
    # SQL-вкладка: экспорт
    # --------------------------------------------------------
    def _export_sql_xlsx(self):
        if self._sql_df is None or self._sql_df.empty:
            messagebox.showinfo("Нет данных", "Сначала выполните SQL-запрос.")
            return
        init = os.path.dirname(self.db_path or os.getcwd())
        f = filedialog.asksaveasfilename(
            title="Сохранить SQL-результат в Excel", initialdir=init,
            defaultextension=".xlsx",
            filetypes=[("Excel (*.xlsx)", "*.xlsx")])
        if not f:
            return
        try:
            with pd.ExcelWriter(f, engine='openpyxl') as writer:
                self._sql_df.to_excel(writer, sheet_name='Результат', index=False)
            messagebox.showinfo("Готово", f"Файл сохранён:\n{f}")
        except PermissionError:
            messagebox.showerror("Файл открыт", "Закройте файл в Excel и повторите.")
        except Exception as e:
            messagebox.showerror("Ошибка экспорта", str(e))

    def _export_sql_csv(self):
        if self._sql_df is None or self._sql_df.empty:
            messagebox.showinfo("Нет данных", "Сначала выполните SQL-запрос.")
            return
        init = os.path.dirname(self.db_path or os.getcwd())
        f = filedialog.asksaveasfilename(
            title="Сохранить SQL-результат в CSV", initialdir=init,
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")])
        if not f:
            return
        try:
            self._sql_df.to_csv(f, index=False, sep=';', encoding='utf-8-sig')
            messagebox.showinfo("Готово", f"Файл сохранён:\n{f}")
        except Exception as e:
            messagebox.showerror("Ошибка экспорта", str(e))

    def _export_sql_parquet(self):
        if self._sql_df is None or self._sql_df.empty:
            messagebox.showinfo("Нет данных", "Сначала выполните SQL-запрос.")
            return
        if not ensure_package('pyarrow'):
            messagebox.showerror(
                "Не установлен pyarrow",
                "Для экспорта в Parquet нужен пакет pyarrow.\n"
                "Установите вручную: pip install pyarrow")
            return
        init = os.path.dirname(self.db_path or os.getcwd())
        f = filedialog.asksaveasfilename(
            title="Сохранить SQL-результат в Parquet", initialdir=init,
            defaultextension=".parquet",
            filetypes=[("Parquet (*.parquet)", "*.parquet")])
        if not f:
            return
        try:
            self._sql_df.to_parquet(f, index=False)
            messagebox.showinfo("Готово", f"Файл сохранён:\n{f}")
        except Exception as e:
            messagebox.showerror("Ошибка экспорта", str(e))


# ============================================================
# ТОЧКА ВХОДА
# ============================================================
if __name__ == "__main__":
    root = tk.Tk()
    app = EvrazTabelDBApp(root)
    root.mainloop()
