import json
import os
import re
import urllib.request
import urllib.error

DB_FILE = "sources.json"


def load_active_sources():
    if not os.path.exists(DB_FILE):
        print(f"❌ Файл {DB_FILE} не найден.")
        return []
    with open(DB_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    return [s for s in data if s.get("active")]


def fetch_m3u_channels(source):
    """Скачивает плейлист и возвращает список словарей с каналами."""
    url = source["url"]
    name = source["name"]
    priority = source.get("priority", 99)
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    req = urllib.request.Request(url, headers=headers)
    channels = []

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            lines = resp.read().decode("utf-8", errors="ignore").splitlines()
    except Exception as e:
        print(f"⚠️ Не удалось загрузить «{name}»: {e}")
        return channels

    current_info = None
    for line in lines:
        line = line.strip()
        if line.startswith("#EXTINF:"):
            comma_idx = line.rfind(",")
            ch_name = line[comma_idx + 1:].strip() if comma_idx != -1 else "Без названия"
            group_match = re.search(r'group-title="([^"]*)"', line)
            group = group_match.group(1) if group_match else "Без группы"
            current_info = {
                "name": ch_name,
                "group": group,
                "extinf": line,
                "source": name,
                "priority": priority,
            }
        elif line and not line.startswith("#") and current_info:
            current_info["url"] = line
            channels.append(current_info)
            current_info = None

    return channels


def check_stream(url, timeout=5):
    """Быстро проверяет, отвечает ли видеопоток."""
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def main():
    sources = load_active_sources()
    if not sources:
        return

    print(f"⏳ Загружаю каналы из {len(sources)} активных источников в память...")
    all_channels = []
    for src in sources:
        chs = fetch_m3u_channels(src)
        all_channels.extend(chs)
        print(f"   • {src['name']}: загружено {len(chs)} кан.")

    print(f"\n✅ Готово! В памяти {len(all_channels)} каналов.\n")

    while True:
        query = input("🔍 Введите название канала для поиска (или 'exit' для выхода): ").strip()
        if not query or query.lower() == "exit":
            break

        # Ищем совпадения без учета регистра и сортируем по приоритету источника
        matches = [
            ch for ch in all_channels
            if query.lower() in ch["name"].lower()
        ]
        matches.sort(key=lambda x: x["priority"])

        if not matches:
            print("❌ Ничего не найдено.\n")
            continue

        print(f"\nНайдено совпадений: {len(matches)}. Показываю топ-15 по приоритету:\n")
        top_matches = matches[:15]

        do_check = input("Проверить, какие из этих 15 ссылок сейчас работают? (y/n): ").strip().lower() == "y"
        print("-" * 70)

        for idx, ch in enumerate(top_matches, 1):
            status = ""
            if do_check:
                is_live = check_stream(ch["url"])
                status = "🟢 РАБОТАЕТ | " if is_live else "🔴 МЁРТВ    | "

            print(f"{idx}. {status}{ch['name']} [{ch['group']}] (из: {ch['source']})")
            print(f"   {ch['url']}")

        print("-" * 70 + "\n")


if __name__ == "__main__":
    main()
