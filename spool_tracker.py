import json
import os
import sys
from pathlib import Path

try:
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
except NameError:
    pass

SAFETY_MARGIN = 10.0

SHIFT_MAP = {
    "!": "1", "@": "2", '"': "2", "#": "3", "№": "3",
    "$": "4", ";": "4", "%": "5", "^": "6", ":": "6",
    "&": "7", "?": "7", "*": "8", "(": "9", ")": "0"
}


def get_app_dir() -> Path:
    if "pydroid" in sys.executable.lower() or os.environ.get("PYDROID"):
        app_dir = Path(os.path.dirname(os.path.abspath(__file__)))
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home()))
        app_dir = base / "SpoolTracker"
    elif sys.platform == "darwin":
        app_dir = Path.home() / "Library" / "Application Support" / "SpoolTracker"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
        app_dir = base / "spool-tracker"
    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir


APP_DIR = get_app_dir()
FILE_NAME = APP_DIR / "spools.json"


def clean_number(text: str) -> float:
    fixed = "".join(SHIFT_MAP.get(ch, ch) for ch in text)
    cleaned = "".join(ch for ch in fixed if ch.isdigit() or ch in ".,-")
    if not cleaned or cleaned in ("-", ".", ",", "-.", "-,"):
        raise ValueError("Пустой ввод")
    try:
        return float(cleaned.replace(",", "."))
    except ValueError:
        raise ValueError("Не число")


def migrate_old_file() -> None:
    old = Path("spools.json")
    if old.exists() and not FILE_NAME.exists():
        try:
            old.rename(FILE_NAME)
            print(f"📦 Перенёс старый spools.json в {FILE_NAME}")
        except OSError:
            print(f"⚠️ Не смог перенести старый spools.json")


def load_data() -> dict:
    if FILE_NAME.exists():
        try:
            with open(FILE_NAME, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError("Не словарь")
            return data
        except (json.JSONDecodeError, OSError, ValueError):
            print("⚠️ Файл повреждён, начинаем с пустого списка")
            return {}
    return {}


def save_data(data: dict) -> None:
    tmp = FILE_NAME.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)
    os.replace(tmp, FILE_NAME)


def ask_initial_weight() -> float:
    print("\nВыбери начальный вес:")
    print("  [!] Быстрый выбор (1000 / 750 / 500 г)")
    print("  или введи своё число в граммах (обычно 1000)")

    raw = input("Вес: ").strip()

    if raw == "!":
        print("\n=== БЫСТРЫЙ ВЫБОР ВЕСА ===")
        print("  [а] 1 кг   (1000 г)")
        print("  [б] 750 г")
        print("  [в] 500 г")
        print("  [с] Своё число")
        sub = input("Выбор: ").strip().lower()

        if sub in ("а", "a", "1"):
            return 1000.0
        if sub in ("б", "b", "2"):
            return 750.0
        if sub in ("в", "v", "3"):
            return 500.0
        if sub in ("с", "c", "s", "4"):
            raw = input("Своё число в граммах: ").strip()
        else:
            raise ValueError("Неверный выбор")

    weight = clean_number(raw)
    if weight <= 0:
        raise ValueError("Вес должен быть положительным")
    return weight


def main() -> None:
    migrate_old_file()
    spools = load_data()
    while True:
        print("\n=== МОЙ ПЛАСТИК ===")
        if not spools:
            print("Пока пусто. Добавь первую катушку!")
        else:
            for idx, (name, weight) in enumerate(spools.items(), 1):
                print(f"{idx}. {name} — осталось {weight:.1f} г")

        print("\nВведи букву:")
        print("[д] Добавить новую катушку")
        print("[м] Минус пластик после печати")
        print("[п] Проверить, хватит ли на печать")
        print("[у] Удалить катушку")
        print("[г] Где лежат данные")
        print("[в] Выход")

        choice = input("\nТвой выбор: ").strip().lower()

        if choice in ("д", "d", "+"):
            name = input("Название (например, Elegoo PETG Черный): ").strip()
            if not name:
                print("❌ Имя не может быть пустым")
                continue
            if name in spools:
                overwrite = input(f"⚠️ '{name}' уже есть. Перезаписать? [д/н]: ").strip().lower()
                if overwrite not in ("д", "d", "y", "yes"):
                    print("Отмена.")
                    continue
            try:
                weight = ask_initial_weight()
            except ValueError as e:
                print(f"❌ {e}")
                continue
            spools[name] = weight
            save_data(spools)
            print(f"✅ Добавлено: {name} ({weight:.1f} г)")

        elif choice in ("м", "m", "-"):
            if not spools:
                continue
            names = list(spools.keys())
            try:
                num = int(input("Номер катушки: ").strip()) - 1
                if num < 0 or num >= len(names):
                    raise IndexError
                selected = names[num]
                used = clean_number(input("Сколько ушло в граммах (с башней): "))
                if used <= 0:
                    raise ValueError("Списание должно быть положительным")
                if used > spools[selected]:
                    print(f"⚠️ Ушло {used:.1f} г, а на катушке только {spools[selected]:.1f} г!")
                    if input("Списать всё равно (в минус)? [д/н]: ").strip().lower() not in ("д", "d", "y"):
                        continue
                spools[selected] -= used
                save_data(spools)
                print(f"📉 Списано {used:.1f} г. Остаток на [{selected}]: {spools[selected]:.1f} г")
            except (ValueError, IndexError):
                print("❌ Неверный номер или число!")

        elif choice in ("п", "p", "?"):
            if not spools:
                continue
            try:
                need = clean_number(input("Сколько грамм просит слайсер (деталь + башня): "))
                if need <= 0:
                    raise ValueError("Нужно положительное число")
                print(f"\nНа каких катушках хватит (с запасом {SAFETY_MARGIN:.0f} г):")
                found = False
                for name, weight in spools.items():
                    if weight >= need + SAFETY_MARGIN:
                        print(f"✅ {name} (остаток {weight:.1f} г)")
                        found = True
                if not found:
                    print("⚠️ Ни на одной катушке не хватит с безопасным запасом!")
            except ValueError:
                print("❌ Не распознал число!")

        elif choice in ("у", "u", "del"):
            if not spools:
                continue
            names = list(spools.keys())
            try:
                num = int(input("Номер катушки для удаления: ").strip()) - 1
                if num < 0 or num >= len(names):
                    raise IndexError
                selected = names[num]
                if input(f"Точно удалить '{selected}'? [д/н]: ").strip().lower() in ("д", "d", "y"):
                    del spools[selected]
                    save_data(spools)
                    print(f"🗑️ Удалено: {selected}")
            except (ValueError, IndexError):
                print("❌ Неверный номер!")

        elif choice in ("г", "g"):
            print(f"\n📁 Файл данных: {FILE_NAME}")
            print(f"   Существует: {'да' if FILE_NAME.exists() else 'нет'}")
            if FILE_NAME.exists():
                print(f"   Размер: {FILE_NAME.stat().st_size} байт")

        elif choice in ("в", "v", "0", ")"):
            print("Пока! Удачной печати.")
            break


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nПока! Удачной печати.")
