# Лабораторна робота №8 · REST API та асинхронні запити

Купець Максим Романович · ФЕП-33с · Варіант 8

## Мета

Додати API бронювань і паралельну перевірку доступності кількох періодів.

## Реалізація

FastAPI валідує дати та дані гостя. HTTPX використовує спільний клієнт. `TaskGroup` керує задачами, `gather` повертає їх результати, а `Semaphore` обмежує кількість одночасних запитів. Тимчасові помилки повторюються із затримкою.

## Запуск із папки лабораторної

```powershell
python -m alembic upgrade head
python -m hotel_booking.seed
python -m uvicorn hotel_booking.api:app
```

Маршрути доступні в [Swagger UI](http://127.0.0.1:8000/docs). Для пошуку вільних номерів передай `check_in` та `check_out` у форматі YYYY-MM-DD.

У другому терміналі запусти паралельну перевірку двох періодів або тести API.

```powershell
python -m hotel_booking.async_client --period 2027-01-10 2027-01-13 --period 2027-01-11 2027-01-14
python -m pytest tests/test_api.py -v
```
