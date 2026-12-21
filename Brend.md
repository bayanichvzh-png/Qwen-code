---
name: evraz-brand-ui
description: Оформление Python-интерфейсов и макетов в фирменном стиле ЕВРАЗ / ЕВРАЗ Эволюция — цвета, шрифты, логотип, бренд-арт, фоны, иконки, модульная сетка и чек-лист приёмки.
type: instruction
when_to_use: Нужно создать или доработать окно, диалог, таблицу, интерфейс или макет в стиле ЕВРАЗ на Python (Tkinter/ttk, PyQt6/PySide6, CustomTkinter, Kivy, Flet), нарисовать иконку или проверить готовый интерфейс на соответствие брендбуку.
---

# Фирменный стиль ЕВРАЗ для Python-интерфейсов

## 1. Что делает этот навык

Приводит любой новый или дорабатываемый интерфейс к единому фирменному виду:
цвета, шрифты, логотип, бренд-арт, фоны, иконки, сетка. Навык задаёт порядок работы
и правила приёмки, но не заменяет исходники темы: реальные цвета, шрифты и функции
берутся из модуля темы `evraz_theme.py` и папки `assets`, приложенных к задаче.

Если модуль темы или ассеты не приложены — не выдумывать их содержимое. Сначала
запросить их или собрать интерфейс на константах из раздела 5 с пометкой в отчёте,
что модуль темы не подключён.

## 2. Что должно быть на входе

| Ресурс | Назначение | Обязательность |
|---|---|---|
| `evraz_theme.py` | цвета, шрифты, применение темы, логотип, бренд-арт, фоны | обязательно |
| `assets/ЕВРАЗ Эволюция.png` | приоритетный логотип | обязательно, если есть логотип в макете |
| `assets/EVRAZ_Logo_Russian_Positive_RGB.png` | альтернативный логотип | только по явному запросу |
| `assets/фоны/` | фотофоны (`фон_Эволюция 2…7`) | по необходимости |
| Описание задачи | экран, элементы, сценарии, размеры | обязательно |

Пути не хардкодить: корень проекта определяется относительно файла запуска
(см. раздел 3) или переменной окружения `EVRAZ_ROOT`.

## 3. Порядок работы

1. **Уточнить вводные**, если их нет: назначение экрана, размеры, какие элементы нужны,
   есть ли фотофон, нужен ли логотип и бренд-арт.
2. **Выбрать фреймворк** по правилам раздела 4 и сказать об этом в одну строку.
3. **Подключить тему** из `evraz_theme.py` (boilerplate ниже). Никаких локальных
   словарей с цветами и шрифтами.
4. **Собрать каркас**: окно → шапка (логотип + бренд-арт) → контент → действия.
   Фон приложения белый, тёмная тема не используется.
5. **Наполнить контентом** по сетке (раздел 11), соблюдая правила логотипа (6),
   бренд-арта (7), фонов (8), иконок (9).
6. **Прогнать чек-лист** раздела 12 по собственному коду, исправить расхождения.
7. **Отдать результат** с коротким отчётом: фреймворк, какие функции темы использованы,
   какие ассеты не приложены и чем заменены.

### Boilerplate: Tkinter / ttk

```python
import os
import sys
from pathlib import Path

ROOT = Path(os.environ.get("EVRAZ_ROOT", Path(__file__).resolve().parent.parent))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evraz_theme import (
    apply_tk_theme,
    create_logo_label_tk,
    create_logo_on_white_plate_tk,
    brand_art_blocks_tk,
    list_backgrounds,
    get_background,
    EVRAZ_YELLOW, EVRAZ_ORANGE, EVRAZ_RED,
    EVRAZ_BLACK, EVRAZ_WHITE,
)
```

### Boilerplate: PyQt5 / PyQt6 / PySide2 / PySide6

```python
import os
import sys
from pathlib import Path

ROOT = Path(os.environ.get("EVRAZ_ROOT", Path(__file__).resolve().parent.parent))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evraz_theme import (
    get_qt_stylesheet,
    create_logo_label_qt,
    create_logo_on_white_plate_qt,
    brand_art_blocks_qt,
    list_backgrounds,
    get_background,
    EVRAZ_YELLOW, EVRAZ_ORANGE, EVRAZ_RED,
    EVRAZ_BLACK, EVRAZ_WHITE,
)

app.setStyleSheet(get_qt_stylesheet())
```

### Boilerplate: CustomTkinter

```python
import os
import sys
from pathlib import Path

ROOT = Path(os.environ.get("EVRAZ_ROOT", Path(__file__).resolve().parent.parent))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evraz_theme import (
    apply_customtkinter_theme,
    EVRAZ_YELLOW, EVRAZ_ORANGE, EVRAZ_RED,
    EVRAZ_BLACK, EVRAZ_WHITE,
    FONT_FALLBACK, FONT_SIZE_NORMAL, FONT_SIZE_HEADER,
)
```

Для глубоко вложенных проектов вместо ручного `sys.path` можно вызвать
`evraz_theme.bootstrap()`.

## 4. Выбор GUI-фреймворка

| Задача | Фреймворк |
|---|---|
| Утилиты, простые окна, таблицы, скрипты | Tkinter / ttk |
| Современный сложный UI, кастомные виджеты, вёрстка | PyQt6 / PySide6 |
| Лёгкое кроссплатформенное приложение с современным видом | CustomTkinter |
| Мобильные и сенсорные сценарии | Kivy / Flet |

Во всех случаях оформление одинаковое: тема из `evraz_theme`, приоритетный логотип,
только фирменные цвета и шрифты, фоны из `assets/фоны/`, белый фон приложения,
без тёмной темы.

## 5. Цвета

Только значения из `evraz_theme`:

| Переменная | HEX | Назначение |
|---|---|---|
| `EVRAZ_YELLOW` | `#FAB82E` | жёлтый — жидкая сталь |
| `EVRAZ_ORANGE` | `#ED7817` | оранжевый — расплавленный чугун |
| `EVRAZ_RED` | `#E32112` | красный — раскалённый уголь |
| `EVRAZ_BLACK` | `#000000` | основной текст |
| `EVRAZ_WHITE` | `#FFFFFF` | фон, подложка под логотип |

Служебные серые — только границы и таблицы:

`EVRAZ_GRAY_100` `#F5F5F5`, `EVRAZ_GRAY_200` `#E0E0E0`, `EVRAZ_GRAY_400` `#9E9E9E`,
`EVRAZ_GRAY_600` `#616161`, `EVRAZ_GRAY_800` `#212121`.

Синий, зелёный, фиолетовый и прочие цвета запрещены. Исключение — графики и диаграммы,
где допустима палитра брендбука.

## 6. Шрифты

- Основной: **GT Eesti Pro Text**, fallback — **Arial**.
- Размеры: `FONT_SIZE_SMALL` = 9, `FONT_SIZE_NORMAL` = 11, `FONT_SIZE_LARGE` = 14,
  `FONT_SIZE_HEADER` = 18, `FONT_SIZE_TITLE` = 24.
- Bold и Semibold — только для заголовков, вне регламента не использовать.

## 7. Логотип

Приоритетный — **ЕВРАЗ | Эволюция**: `assets/ЕВРАЗ Эволюция.png`.

1. Всегда на белой подложке.
2. Никогда прямо на фото, градиенте или цветной заливке. При небелом фоне —
   `create_logo_on_white_plate_tk()` / `create_logo_on_white_plate_qt()` или белая плашка.
3. Позиция — левый верхний или правый нижний угол (в презентациях допустимы иные).
4. Не растягивать, не перекрашивать, не добавлять тени и градиенты.
5. Охранное поле — не меньше половины высоты логотипа со всех сторон.
6. `EVRAZ_Logo_Russian_Positive_RGB.png` — только по явному запросу заказчика.

## 8. Бренд-арт

1. Не более одной комбинации из трёх блоков на экран.
2. Порядок строго: **жёлтый → оранжевый → красный** (сверху вниз или слева направо).
3. Не накладывать на фото, без теней, градиентов и текстур.
4. Каждый блок используется в макете не более одного раза, элементы не вкладывать друг в друга.

Функции: `brand_art_blocks_tk(parent, orientation="vertical"|"horizontal", size=20)`
и `brand_art_blocks_qt(...)` с теми же параметрами.

## 9. Фоны

- Список: `list_backgrounds()`, поиск по имени: `get_background("фон_Эволюция 7")`.
- При фотофоне логотип — только на белой плашке, бренд-арт на фото не накладывать.
- Фон приложения — белый (`EVRAZ_WHITE`), тёмная тема не используется.

## 10. Иконки и сетка

**Иконки:** только чёрные или белые, сетка построения 30×30, толщина линии — одно
деление сетки. Цветные — только из официального набора ЕВРАЗ.

**Модульная сетка:** короткая сторона макета делится на 30 ячеек; все элементы
выравниваются по сетке. Логотип занимает 6 клеток в печатных макетах, 8 — в экранных,
10 — в наружной рекламе.

## 11. Запрещено

- Менять порядок цветов бренд-арта.
- Накладывать логотип на фото без белой плашки.
- Использовать нефирменные шрифты и цвета.
- Добавлять тени, градиенты и текстуры на логотип и бренд-арт.
- Хардкодить цвета, которые есть в `evraz_theme`.
- Размещать логотип не в углу (кроме презентаций).
- Редактировать логотип: цвета, пропорции, расположение элементов.
- Делать тёмную тему и ставить логотип на тёмный фон без подложки.

## 12. Чек-лист перед сдачей

- [ ] Тема подключена из `evraz_theme`, `sys.path` настроен корректно (или `bootstrap()`).
- [ ] Хардкод-цветов и шрифтов нет — только константы темы.
- [ ] Логотип — `assets/ЕВРАЗ Эволюция.png`, на белой подложке при небелом фоне.
- [ ] Бренд-арт: жёлтый → оранжевый → красный, одна комбинация на экран.
- [ ] Шрифт — GT Eesti Pro Text или Arial, размеры из набора 9/11/14/18/24.
- [ ] Иконки чёрные или белые, 30×30, линия в одно деление.
- [ ] Фон приложения белый, тёмной темы нет.
- [ ] Элементы выровнены по модульной сетке, отступы кратны ячейке.
- [ ] Файлы `.py` сохранены в UTF-8 без BOM.

## 13. Мини-пример (Tkinter)

```python
import os
import sys
from pathlib import Path
import tkinter as tk
from tkinter import ttk

ROOT = Path(os.environ.get("EVRAZ_ROOT", Path(__file__).resolve().parent.parent))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evraz_theme import apply_tk_theme, create_logo_label_tk, brand_art_blocks_tk

root = tk.Tk()
root.title("КГок — пример")
root.geometry("900x600")
apply_tk_theme(root)

header = ttk.Frame(root, padding=16)
header.pack(fill="x")
create_logo_label_tk(header, height=42).pack(side="left")
brand_art_blocks_tk(header, orientation="horizontal", size=14).pack(side="left", padx=16)

content = ttk.Frame(root, padding=24)
content.pack(fill="both", expand=True)
ttk.Label(content, text="Заголовок окна", font=("Arial", 18, "bold")).pack(anchor="w")
ttk.Label(content, text="Подзаголовок в фирменном стиле.").pack(anchor="w", pady=(4, 16))
ttk.Button(content, text="Основное действие").pack(anchor="w", pady=4)
ttk.Button(content, text="Отмена", style="Accent.TButton").pack(anchor="w", pady=4)

root.mainloop()
```

## 14. Частые ошибки и как их избегать

| Симптом | Причина | Что делать |
|---|---|---|
| `ModuleNotFoundError: evraz_theme` | корень проекта не добавлен в `sys.path` | boilerplate из раздела 3 или `bootstrap()` |
| «Плывут» цвета и шрифты | цвета заданы в коде вручную | заменить на константы темы |
| Логотип на фото «грязный» | нет белой плашки | `create_logo_on_white_plate_*` |
| Бренд-арт повторяется | блоки добавлены в каждый экран | одна комбинация на экран |
| Текст не по сетке | произвольные отступы | шаг отступов = ячейка сетки (короткая сторона / 30) |
| Кириллица в именах ломается | файл сохранён не в UTF-8 | сохранить `.py` в UTF-8 без BOM |
