"""
Создаёт .ico для ярлыка из PNG-логотипа.
Использование:
    python make_icon.py                      # из assets/ЕВРАЗ Эволюция.png
    python make_icon.py my_logo.png          # из указанного файла
    python make_icon.py my_logo.png funnel   # вырезать только воронку (правая часть)

Результат: assets/evraz_evolution.ico
"""
import sys
from pathlib import Path

from PIL import Image

ASSETS = Path(__file__).resolve().parent

# Область вырезки воронки в долях от ширины (примерно правая четверть).
# Если воронка обрезается или захватывает лишнее — подкорректируйте числа.
FUNNEL_CROP = (0.72, 0.0, 1.0, 1.0)   # left, top, right, bottom — в долях от размера


def main():
    src_name = sys.argv[1] if len(sys.argv) > 1 else "ЕВРАЗ Эволюция.png"
    mode = sys.argv[2] if len(sys.argv) > 2 else "full"

    src = ASSETS / src_name
    if not src.exists():
        print(f"Файл не найден: {src}")
        sys.exit(1)

    img = Image.open(src).convert("RGBA")

    if mode == "funnel":
        w, h = img.size
        l, t, r, b = FUNNEL_CROP
        box = (int(w * l), int(h * t), int(w * r), int(h * b))
        img = img.crop(box)

    # Автокроп по непрозрачным пикселям
    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)

    # Квадратная подложка — иконки в Windows квадратные
    w, h = img.size
    side = max(w, h)
    square = Image.new("RGBA", (side, side), (255, 255, 255, 0))
    square.paste(img, ((side - w) // 2, (side - h) // 2), img)

    # Список размеров: стандарт Windows
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    out = ASSETS / "evraz_evolution.ico"
    square.save(out, format="ICO", sizes=sizes)
    print(f"OK: {out}")


if __name__ == "__main__":
    main()