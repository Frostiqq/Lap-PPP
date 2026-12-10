import argparse
from decimal import Decimal

from .models import Room, Status
from .services import Hotel, available, cheapest, potential_revenue


def sample_rooms() -> list[Room]:
    return [
        Room(101, "standard", Decimal("950")),
        Room(102, "standard", Decimal("1050"), Status.BOOKED),
        Room(201, "suite", Decimal("1850")),
    ]


def menu() -> None:
    hotel = Hotel(sample_rooms())
    while True:
        print("\n1. Available  2. Book  3. Cancel  4. Cheapest  5. Revenue  0. Exit")
        try:
            command = input("> ").strip()
            if command == "0":
                return
            if command == "1":
                for room in available(hotel.rooms.values()):
                    print(room.number, room.room_type, room.price, "UAH")
            elif command in {"2", "3"}:
                number = int(input("Room number: "))
                status = Status.BOOKED if command == "2" else Status.AVAILABLE
                print(hotel.set_booking(number, status).status)
            elif command == "4":
                print(cheapest(available(hotel.rooms.values())) or "No free rooms")
            elif command == "5":
                print(f"{potential_revenue(hotel.rooms.values()):.2f} UAH/night")
            else:
                print("Unknown command")
        except ValueError as exc:
            print(exc)
        except EOFError:
            return


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true", help="Run the object-oriented booking scenario")
    if parser.parse_args().demo:
        from .demo import main as run_demo

        run_demo()
    else:
        menu()


if __name__ == "__main__":
    main()
