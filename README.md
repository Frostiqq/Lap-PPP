# Професійний Python · Варіант 8

**Система бронювання готелю.** Купець Максим Романович, ФЕП-33с.

| № | Тема | Реалізація |
|---|---|---|
| 1 | Структура Python-проєкту та Git | Консольне меню, вільні номери, бронювання, скасування, найнижча ціна і потенційна виручка |
| 2 | Колекції та функції | Типи, групування, статуси, середня ціна, статистика, декоратор вимірювання часу |
| 3 | Ітератори й генератори | Потоковий CSV, валідація, фільтри, пакети, islice, eager/lazy порівняння |
| 4 | ООП та типізація | Room, StandardRoom, Suite, Guest і Booking, generic repository, інтерфейси оплати й сповіщення |
| 5 | Файли та помилки | YAML, CSV → JSON, strict/tolerant, логування, атомарна заміна вихідного файла |
| 6 | Тестування | pytest, fixtures, parametrization, tmp_path, monkeypatch, Mock, AsyncMock, branch coverage |
| 7 | SQLite | ORM-схема, SQL-репозиторії, CRUD, історія, транзакція, міграції Alembic |
| 8 | REST API та asyncio | FastAPI, Swagger, HTTPX, TaskGroup/gather, Semaphore, timeout і retry |

## Встановлення на Windows

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Проєкт підтримує Python 3.11+. У командах нижче `python` — інтерпретатор із цього середовища. У PowerShell без активації заміни його на `.\.venv\Scripts\python.exe`.

## Лабораторні 1–6

```powershell
python -m hotel_booking.main
python -m hotel_booking.analytics
python -m hotel_booking.benchmark 10000 100000 500000
python -m mypy src
python -m hotel_booking.exchange examples/rooms.csv rooms.json examples/config.yaml --log import.log
python -m pytest -v --cov=hotel_booking --cov-branch --cov-report=term-missing --cov-report=html
```

Консольне меню використовує демонстраційні дані в пам'яті. Преміум номер `Suite` у Lab 4 має націнку 20%. Оплата та сповіщення подані як інтерфейси з демонстрацією через тести. Потенційна виручка — вартість усіх номерів за повної зайнятості, помножена на кількість ночей. У Lab 1–3 і Lab 7–8 використовуються ціни з відповідних наборів даних.

Приклад CSV має три коректні та два некоректні рядки. Додай `--strict`, щоб зупинити імпорт після першої помилки. Попередній JSON зберігається, якщо strict-імпорт завершується помилкою. Грошові суми в JSON записуються рядками для збереження десяткової точності.

## Лабораторні 7–8

На новій БД спочатку застосуй міграції, потім додай демонстраційні номери.

```powershell
python -m alembic upgrade head
python -m hotel_booking.seed
python -m uvicorn hotel_booking.api:app
```

Swagger UI доступний за адресою http://127.0.0.1:8000/docs.

| Метод | Шлях | Призначення |
|---|---|---|
| GET | /rooms | Список номерів |
| GET | /rooms/available | Вільні номери на період |
| GET | /rooms/cheapest | Найдешевший вільний номер |
| GET | /rooms/revenue | Потенційна виручка за `nights` |
| POST | /guests | Реєстрація гостя |
| POST | /reservations | Створення бронювання |
| GET | /reservations | Історія |
| GET | /reservations/{booking_id} | Перегляд активного бронювання |
| DELETE | /reservations/{booking_id} | Скасування |

Для `available` та `cheapest` потрібні `check_in` і `check_out` у форматі YYYY-MM-DD. Фільтри `room_type` та `max_price` необов'язкові. День виїзду може бути днем заїзду наступного гостя. При перетині двох активних бронювань API повертає 409. Статус у загальному списку відображає наявність активних записів, а перевірка доступності враховує конкретний період.

В іншому терміналі можна паралельно перевірити два періоди.

```powershell
python -m hotel_booking.async_client --period 2027-01-10 2027-01-13 --period 2027-01-11 2027-01-14
```
