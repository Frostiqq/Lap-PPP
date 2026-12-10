# Lab 4 · Діаграма класів

```mermaid
classDiagram
    Room <|-- StandardRoom
    Room <|-- Suite
    ReservationService --> Room
    ReservationService --> Booking
    ReservationService --> Guest
    ReservationService --> Repository
    ReservationService --> PaymentGateway
    ReservationService --> Notifier
    Repository <|.. InMemoryRepository
```

Спадкування задає спільні правила валідації номерів. `Suite` перевизначає тариф. Сервіс отримує репозиторій, оплату та сповіщення через конструктор. Під час тестування ці залежності можна замінити, щоб окремо перевірити відмову оплати або запису.

Команда `python -m mypy examples/type_errors.py` демонструє три навмисні помилки типів. Перевірку робочого пакета запускай командою `python -m mypy src`.
