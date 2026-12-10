import json
import os
import re
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

DB_FILE = "sources.json"
OUTPUT_DIR = "sorted_playlists"
MAX_WORKERS = 50  # Количество одновременных проверок потоков
TIMEOUT = 6       # Сколько секунд ждать ответа от канала

# Словарь для объединения похожих названий категорий в единые
GROUP_MAP = {
    "кино": "Кино", "фильмы": "Кино", "movies": "Кино", "cinema": "Кино", "film": "Кино",
    "новости": "Новости", "news": "Новости", "информационные": "Новости",
    "спорт": "Спорт", "спортивные": "Спорт", "sports": "Спорт", "sport": "Спорт",
    "детские": "Детские", "детям": "Детские", "kids": "Детские", "children": "Детские", "мультфильмы": "Детские",
    "музыка": "Музыкальные", "музыкальные": "Музыкальные", "music": "Музыкальные",
    "познавательные": "Познавательные", "документальные": "Познавательные", "documentary": "Познавательные", "наука": "Познавательные",
    "развлекательные": "Развлекательные", "entertainment": "Развлекательные", "юмор": "Развлекательные",
    "федеральные": "Федеральные", "общие": "Федеральные", "general": "Федеральные",
    "региональные": "Региональные", "regional": "Региональные",
    "радио": "Радио", "radio": "Радио",
    "18+": "Взрослые 18+", "взрослые": "Взрослые 18+", "adult": "Взрослые 18+", "xxx": "Взрослые 18+"
}


def normalize_group(raw_group):
    """Приводит название категории к единому красивому виду."""
    if not raw_group:
        return "Разное"
    g_low = raw_group.lower().strip()
    for key, clean_name in GROUP_MAP.items():
        if key in g_low:
            return clean_name
    return raw_group.strip().capitalize()


def detect_country(extinf, name, group, source_name):
    """Определяет код страны (ru, kz, by, ua, us и т.д.) по тегам и названию."""
    # 1. Ищем явный тег tvg-country="RU"
    m_country = re.search(r'tvg-country="([a-zA-Z]{2})"', extinf)
    if m_country:
        return m_country.group(1).lower()

    # 2. Ищем домен в tvg-id="Perviy.ru" или "Khabar.kz"
    m_id = re.search(r'tvg-id="[^"]+\.([a-zA-Z]{2})"', extinf)
    if m_id:
        code = m_id.group(1).lower()
        if code not in ("tv", "hd", "sd"):  # исключаем .tv как домен Тувалу
            return code

    # 3. Ищем пометки в названии канала, например [RU], (KZ), | BY |
    m_tag = re.search(r'[\[\(\|]\s*(ru|rus|kz|by|ua|uz|kg|am|az|ge|md|us|uk|de|fr|it|es|tr)\s*[\]\)\|]', name.lower())
    if m_tag:
        code = m_tag.group(1)
        return "ru" if code == "rus" else code

    # 4. Проверяем характерные слова для стран СНГ
    full_text = f"{name} {group}".lower()
    if any(w in full_text for w in ["казахстан", "qazaq", "ktk", "ктк", "хабар", "khabar", "astana", "алматы"]):
        return "kz"
    if any(w in full_text for w in ["беларусь", "belarus", "онт", "ств", "мир беларусь", "витебск", "гродно"]):
        return "by"
    if any(w in full_text for w in ["украина", "ukraine", "1+1", "інтер", "ictv", "стб", "уніан"]):
        return "ua"
    if any(w in full_text for w in ["узбекистан", "uzbek", "toshkent", "sevimli", "zo'r"]):
        return "uz"

    # 5. Если есть русские буквы или источник помечен как российский — относим к RU
    if re.search(r'[а-яА-ЯёЁ]', name) or "russia" in source_name.lower() or "ru" in source_name.lower():
        return "ru"

    return "other"


def load_active_sources():
    if not os.path.exists(DB_FILE):
        print(f"❌ Файл {DB_FILE} не найден.")
        return []
    with open(DB_FILE, "r", encoding="utf-8") as f:
        return [s for s in json.load(f) if s.get("active")]


def fetch_m3u(source):
    url = source["url"]
    src_name = source["name"]
    priority = source.get("priority", 99)
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    req = urllib.request.Request(url, headers=headers)
    items = []

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            lines = resp.read().decode("utf-8", errors="ignore").splitlines()
    except Exception as e:
        print(f"⚠️ Не удалось скачать «{src_name}»: {e}")
        return items

    current = None
    for line in lines:
        line = line.strip()
        if line.startswith("#EXTINF:"):
            comma_idx = line.rfind(",")
            ch_name = line[comma_idx + 1:].strip() if comma_idx != -1 else ""
            group_match = re.search(r'group-title="([^"]*)"', line)
            raw_group = group_match.group(1).strip() if group_match else ""
            logo_match = re.search(r'tvg-logo="([^"]*)"', line)
            logo = logo_match.group(1).strip() if logo_match else ""

            current = {
                "name": ch_name,
                "raw_group": raw_group,
                "group": normalize_group(raw_group),
                "logo": logo,
                "country": detect_country(line, ch_name, raw_group, src_name),
                "priority": priority,
            }
        elif line and not line.startswith("#") and current:
            if current["name"] and line.startswith(("http://", "https://")):
                current["url"] = line
                items.append(current)
            current = None

    return items


def check_stream(channel):
    """Проверяет, отвечает ли поток и отдаёт ли он реальные данные."""
    url = channel["url"]
    headers = {"User-Agent": "VLC/3.0.18 LibVLC/3.0.18"}
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            if resp.status == 200:
                # Пробуем прочитать первые 512 байт потока, чтобы отсеять пустые ссылки
                chunk = resp.read(512)
                if len(chunk) > 0:
                    return channel
    except Exception:
        pass
    return None


def main():
    sources = load_active_sources()
    if not sources:
        return

    # Сортируем источники по приоритету
    sources.sort(key=lambda x: x.get("priority", 99))

    print(f"📥 Скачиваю плейлисты из {len(sources)} источников...")
    unique_by_url = {}
    for src in sources:
        chs = fetch_m3u(src)
        for ch in chs:
            # Убираем дубликаты по URL (сохраняем вариант из более приоритетного источника)
            if ch["url"] not in unique_by_url:
                unique_by_url[ch["url"]] = ch
        print(f"   • {src['name']}: получено {len(chs)} каналов")

    channels_to_check = list(unique_by_url.values())
    total = len(channels_to_check)
    print(f"\n🔍 Уникальных ссылок для проверки: {total}")

    # Опция фильтрации перед проверкой, чтобы сэкономить время
    only_cis = input("Проверять только СНГ (ru, kz, by, ua, uz) или все 70k+? (cis / all): ").strip().lower()
    if only_cis == "cis":
        cis_codes = {"ru", "kz", "by", "ua", "uz", "kg", "am", "az", "ge", "md"}
        channels_to_check = [c for c in channels_to_check if c["country"] in cis_codes]
        total = len(channels_to_check)
        print(f"🎯 Отфильтровано для СНГ: {total} ссылок.")

    print(f"\n🚀 Запускаю проверку в {MAX_WORKERS} потоков. Это займёт пару минут...\n")

    working_channels = []
    checked_count = 0

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = [executor.submit(check_stream, ch) for ch in channels_to_check]
        for future in as_completed(futures):
            checked_count += 1
            res = future.result()
            if res:
                working_channels.append(res)

            # Выводим прогресс каждые 250 проверенных каналов
            if checked_count % 250 == 0 or checked_count == total:
                print(f"   Проверено: {checked_count}/{total} | Рабочих найдено: {len(working_channels)}")

    print(f"\n✅ Проверка завершена! Рабочих каналов: {len(working_channels)}")

    if not working_channels:
        return

    # Создаём папку для готовых плейлистов
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Группируем по странам, а внутри стран — по категориям
    by_country = defaultdict(lambda: defaultdict(list))
    for ch in working_channels:
        by_country[ch["country"]][ch["group"]].append(ch)

    print(f"\n💾 Сохраняю файлы в папку «{OUTPUT_DIR}/»:\n")
    for country, groups in sorted(by_country.items()):
        filename = os.path.join(OUTPUT_DIR, f"{country}.m3u")
        country_total = sum(len(items) for items in groups.values())

        with open(filename, "w", encoding="utf-8") as f:
            f.write('#EXTM3U url-tvg="https://epg.one/epg2.xml.gz"\n')
            # Сортируем категории по алфавиту
            for group_name in sorted(groups.keys()):
                # Сортируем каналы внутри категории по названию
                for ch in sorted(groups[group_name], key=lambda x: x["name"].lower()):
                    logo_attr = f' tvg-logo="{ch["logo"]}"' if ch["logo"] else ""
                    f.write(f'#EXTINF:-1 group-title="{group_name}"{logo_attr}, {ch["name"]}\n')
                    f.write(f'{ch["url"]}\n')

        print(f"   📄 {country}.m3u — {country_total} рабочих каналов ({len(groups)} кат.)")

    print("\n🎉 Готово! Все рабочие потоки разложены по странам и категориям.")


if __name__ == "__main__":
    main()
