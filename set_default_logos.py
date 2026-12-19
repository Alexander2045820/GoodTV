import os
import re

PLAYLIST_PATH = os.path.join("GoodTV", "GoodTV.m3u")
YOUR_LOGO_PREFIX = "https://raw.githubusercontent.com/Alexander2045820/GoodTV/"
DEFAULT_LOGO = "https://raw.githubusercontent.com/Alexander2045820/GoodTV/refs/heads/main/logo/name.png"

# Если поставить True — скрипт сохранит старые логотипы со сторонних сайтов и поставит заглушку только там, где tvg-logo вообще нет.
# Если оставить False — оставит только твои логотипы из папки logo/, а остальные заменит на заглушку name.png.
KEEP_EXTERNAL_LOGOS = False

def main():
    if not os.path.exists(PLAYLIST_PATH):
        print(f"❌ Файл не найден: {PLAYLIST_PATH}")
        return

    with open(PLAYLIST_PATH, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()

    new_lines = []
    kept_count = 0
    placeholder_count = 0

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("#EXTINF:"):
            comma_idx = stripped.rfind(",")
            if comma_idx != -1:
                meta_part = stripped[:comma_idx].rstrip()
                ch_name = stripped[comma_idx + 1:].strip()

                logo_match = re.search(r'tvg-logo="([^"]*)"', meta_part)
                current_logo = logo_match.group(1).strip() if logo_match else ""

                # Проверяем, нужно ли оставить текущий логотип
                is_your_logo = current_logo.startswith(YOUR_LOGO_PREFIX) and current_logo != DEFAULT_LOGO
                is_valid_external = KEEP_EXTERNAL_LOGOS and current_logo.startswith("http") and current_logo != DEFAULT_LOGO

                if is_your_logo or is_valid_external:
                    kept_count += 1
                    new_lines.append(line)
                    continue

                # Иначе ставим или заменяем на заглушку name.png
                if logo_match:
                    meta_part = re.sub(r'tvg-logo="[^"]*"', f'tvg-logo="{DEFAULT_LOGO}"', meta_part)
                else:
                    meta_part = f'{meta_part} tvg-logo="{DEFAULT_LOGO}"'

                placeholder_count += 1
                new_lines.append(f"{meta_part},{ch_name}\n")
                continue

        new_lines.append(line)

    with open(PLAYLIST_PATH, "w", encoding="utf-8") as f:
        f.writelines(new_lines)

    print("✅ Обработка плейлиста завершена!")
    print(f"   🖼 Оставлено настроенных логотипов: {kept_count}")
    print(f"   🟠 Проставлено заглушек (name.png): {placeholder_count}")

if __name__ == "__main__":
    main()
