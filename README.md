# Професійний Python · Варіант 8

Система бронювання готелю. Купець Максим Романович, ФЕП-33с.

| Папка | Лабораторна робота |
|---|---|
| [Lab_01](Lab_01) | Консольне бронювання |
| [Lab_02](Lab_02) | Пошук, групування та статистика |
| [Lab_03](Lab_03) | Потокова обробка CSV |
| [Lab_04](Lab_04) | Об'єктна модель та типізація |
| [Lab_05](Lab_05) | Імпорт CSV, YAML та експорт JSON |
| [Lab_06](Lab_06) | Тести й покриття коду |
| [Lab_07](Lab_07) | SQLite, транзакції та міграції |
| [Lab_08](Lab_08) | FastAPI та асинхронні запити |

Кожна папка має власний `pyproject.toml` і README з командами запуску.

## Запуск у Windows

```powershell
cd Lab_01
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m hotel_booking.main
```

Для лабораторних №4–8 використай `-m pip install -e ".[dev]"`, щоб установити інструменти перевірки. У командах з README лабораторної можна замінити `python` на `.\.venv\Scripts\python.exe`.
