import json
import os
import urllib.request
import urllib.error
from datetime import datetime

DB_FILE = "sources.json"


def load_db():
    """Загружает базу из JSON-файла."""
    if not os.path.exists(DB_FILE):
        return []
    with open(DB_FILE, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            print("⚠️ Ошибка чтения JSON. Проверьте синтаксис файла.")
            return []


def save_db(data):
    """Сохраняет базу в JSON-файл с красивым форматированием."""
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def check_playlist_url(url, timeout=10):
    """Проверяет доступность ссылки и считает количество каналов (#EXTINF)."""
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            if response.status != 200:
                return False, 0, f"HTTP ошибка {response.status}"

            content = response.read().decode("utf-8", errors="ignore")
            if "#EXTM3U" not in content and "#EXTINF" not in content:
                return False, 0, "Файл не похож на M3U-плейлист"

            count = content.count("#EXTINF:")
            return True, count, "ОК"

    except urllib.error.HTTPError as e:
        return False, 0, f"HTTP ошибка {e.code}"
    except urllib.error.URLError as e:
        return False, 0, f"Ошибка соединения: {e.reason}"
    except Exception as e:
        return False, 0, f"Ошибка: {e}"


def add_source():
    """Добавляет новый источник в базу с предварительной проверкой."""
    db = load_db()

    url = input("\n🔗 Вставьте прямую ссылку на M3U-плейлист: ").strip()
    if not url:
        print("❌ Ссылка не может быть пустой.")
        return

    # Проверка на дубликаты
    for item in db:
        if item["url"].lower() == url.lower():
            print(f"⚠️ Эта ссылка уже есть в базе под именем: «{item['name']}»")
            return

    print("⏳ Проверяю ссылку и считаю каналы...")
    is_ok, count, msg = check_playlist_url(url)

    if not is_ok:
        print(f"❌ Проверка не пройдена: {msg}")
        force = input("Всё равно добавить в базу как неактивный? (y/n): ").strip().lower()
        if force != "y":
            return

    name = input("📝 Придумайте название для источника: ").strip() or "Без названия"
    notes = input("💬 Заметка (необязательно, нажмите Enter): ").strip()

    try:
        priority = int(input("⭐ Приоритет (1 — высший, по умолчанию 3): ").strip() or "3")
    except ValueError:
        priority = 3

    new_entry = {
        "name": name,
        "url": url,
        "active": is_ok,
        "priority": priority,
        "channels_count": count,
        "notes": notes,
        "last_checked": datetime.now().strftime("%Y-%m-%d"),
    }

    db.append(new_entry)
    # Сортируем базу по приоритету (сначала 1, потом 2 и т.д.)
    db.sort(key=lambda x: x.get("priority", 99))
    save_db(db)

    status_text = f"активен, каналов: {count}" if is_ok else "неактивен"
    print(f"✅ Источник «{name}» сохранён ({status_text})!")


def check_all_sources():
    """Проверяет все источники в базе и обновляет их статус."""
    db = load_db()
    if not db:
        print("📭 База пуста.")
        return

    print(f"\n🔄 Начинаю проверку {len(db)} источников...\n")
    today = datetime.now().strftime("%Y-%m-%d")

    for item in db:
        print(f"Проверяю: {item['name']}...", end=" ", flush=True)
        is_ok, count, msg = check_playlist_url(item["url"])
        item["active"] = is_ok
        item["channels_count"] = count
        item["last_checked"] = today

        if is_ok:
            print(f"✅ Работает (каналов: {count})")
        else:
            print(f"❌ Недоступен ({msg})")

    save_db(db)
    print("\n💾 База данных успешно обновлена!")


def show_stats():
    """Выводит краткую сводку по базе."""
    db = load_db()
    if not db:
        print("📭 База пуста.")
        return

    active_list = [x for x in db if x.get("active")]
    total_channels = sum(x.get("channels_count", 0) for x in active_list)

    print(f"\n📊 Всего источников: {len(db)} | Рабочих: {len(active_list)} | Суммарно каналов: {total_channels}")
    print("-" * 70)
    for idx, item in enumerate(db, 1):
        status = "🟢" if item.get("active") else "🔴"
        print(f"{idx}. {status} [{item.get('priority', '-')}] {item['name']} — {item.get('channels_count', 0)} кан. (пров. {item.get('last_checked', '—')})")


if __name__ == "__main__":
    while True:
        print("\n=== 🗄️ Менеджер базы IPTV-источников ===")
        print("1. Показать список источников")
        print("2. Добавить новую ссылку (с проверкой)")
        print("3. Проверить работоспособность всех ссылок в базе")
        print("0. Выход")

        choice = input("\nВыберите действие: ").strip()
        if choice == "1":
            show_stats()
        elif choice == "2":
            add_source()
        elif choice == "3":
            check_all_sources()
        elif choice == "0":
            break
        else:
            print("Неверный ввод, попробуйте снова.")
