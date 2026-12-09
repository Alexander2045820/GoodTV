import os
import re
from collections import defaultdict


def parse_m3u(file_path):
    """Читает M3U файл и группирует названия каналов по категориям."""
    categories = defaultdict(list)
    total_count = 0

    if not os.path.exists(file_path):
        print(f"⚠️ Файл не найден: {file_path}")
        return categories, total_count

    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if line.startswith("#EXTINF:"):
                # Ищем название группы в атрибуте group-title="..."
                group_match = re.search(r'group-title="([^"]*)"', line)
                group_name = (
                    group_match.group(1).strip()
                    if group_match and group_match.group(1).strip()
                    else "Без категории"
                )

                # Ищем название канала (всё, что идёт после последней запятой)
                comma_idx = line.rfind(",")
                if comma_idx != -1:
                    channel_name = line[comma_idx + 1 :].strip()
                    if channel_name:
                        categories[group_name].append(channel_name)
                        total_count += 1

    return categories, total_count


def generate_markdown(title, description, raw_url, categories, total_count, output_path):
    """Создаёт красиво оформленный .md файл со списком по категориям."""
    lines = [
        f"# {title}\n",
        f"{description}\n",
        f"**Всего позиций:** `{total_count}` | **Категорий:** `{len(categories)}`\n",
        f"🔗 **Прямая ссылка на плейлист:** `{raw_url}`\n",
        "⬅️ [Вернуться на главную страницу](../README.md)\n",
        "---\n",
        "## 📑 Оглавление\n",
    ]

    # Генерируем кликабельное оглавление с якорями для GitHub
    for group, items in categories.items():
        # GitHub превращает заголовки в якоря: нижний регистр, пробелы -> дефисы, спецсимволы удаляются
        anchor = re.sub(r"[^\w\s-]", "", group.lower()).strip().replace(" ", "-")
        lines.append(f"* [{group}](#{anchor}) (`{len(items)}`)")

    lines.append("\n---\n")

    # Генерируем сами списки каналов по категориям
    for group, items in categories.items():
        lines.append(f"### {group} ({len(items)})\n")
        # Убираем дубликаты внутри одной группы, сохраняя порядок (если нужно — можно убрать)
        for idx, item in enumerate(items, 1):
            lines.append(f"{idx}. {item}")
        lines.append("\n[⬆️ Наверх](#-оглавление)\n")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"✅ Файл успешно создан: {output_path} (позиций: {total_count})")


def update_main_readme(readme_path, tv_count, med_count):
    """Обновляет счётчик каналов в главном README.md."""
    if not os.path.exists(readme_path):
        return

    with open(readme_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Обновляем число ТВ-каналов в таблице главного README
    new_content = re.sub(
        r"(\|\s*\*\*📡 Основной ТВ-лист\*\*\s*\|\s*\*\*)\d+(\*\*)",
        rf"\g<1>{tv_count}\g<2>",
        content,
    )

    if new_content != content:
        with open(readme_path, "w", encoding="utf-8") as f:
            f.write(new_content)
        print(f"🔄 Счётчик в {readme_path} обновлён на {tv_count}")


if __name__ == "__main__":
    # Пути к файлам (относительно корня репозитория)
    tv_m3u = os.path.join("GoodTV", "GoodTV.m3u")
    med_m3u = os.path.join("GoodTV", "GoodTV_Mediateka.m3u")

    tv_md = os.path.join("GoodTV", "CHANNELS.md")
    med_md = os.path.join("GoodTV", "MEDIATEKA.md")
    readme_md = "README.md"

    # 1. Обрабатываем основной ТВ-лист
    tv_cats, tv_total = parse_m3u(tv_m3u)
    if tv_total > 0:
        generate_markdown(
            title="📡 Список телеканалов и радиостанций GoodTV",
            description="Полный актуальный список каналов основного плейлиста, разбитый по тематическим категориям.",
            raw_url="https://raw.githubusercontent.com/Alexander2045820/GoodTV/refs/heads/main/GoodTV/GoodTV.m3u",
            categories=tv_cats,
            total_count=tv_total,
            output_path=tv_md,
        )
        update_main_readme(readme_md, tv_total, 0)

    # 2. Обрабатываем медиатеку
    med_cats, med_total = parse_m3u(med_m3u)
    if med_total > 0:
        generate_markdown(
            title="🎬 Каталог медиатеки GoodTV",
            description="Полный список фильмов, мультфильмов, сериалов и документальных циклов в медиатеке.",
            raw_url="https://raw.githubusercontent.com/Alexander2045820/GoodTV/refs/heads/main/GoodTV/GoodTV_Mediateka.m3u",
            categories=med_cats,
            total_count=med_total,
            output_path=med_md,
        )
