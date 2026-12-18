"""Text-based menu (required by the brief). Run: python menu.py"""

from database import TaxiSystemManager
from models import *


def choose(title, options):
    """Show a numbered menu; return the chosen key, or None for Back."""
    print(f"\n=== {title} ===")
    for number, text in enumerate(options, 1):
        print(f" {number}. {text}")
    print(" 0. Back")
    while True:
        answer = input("Choose: ").strip()
        if answer == "0":
            return None
        if answer.isdigit() and 1 <= int(answer) <= len(options):
            return options[int(answer) - 1]
        print("Please enter a number from the list.")


def ask(*prompts):
    return [input(f"{p}: ").strip() for p in prompts]


def ask_trip():
    print("Vehicles:", ", ".join(VEHICLES), "| Payment:", ", ".join(PAYMENTS))
    return ask("Pickup", "Drop-off", "Date (YYYY-MM-DD)", "Time (HH:MM)",
               "Vehicle", "Passengers", "Payment", "Note (optional)")


def show(bookings):
    if not bookings:
        print("No bookings to show.")
    for b in bookings:
        print(f"{b.booking_id} | {b.date} {b.time} | {b.pickup} -> {b.dropoff} | "
              f"{b.vehicle_type} | Rs {b.fare} | {b.driver_id} | {b.status}")


def customer_menu(db, user):
    while option := choose(f"Passenger: {user.name}",
                           ["Book a taxi", "View bookings", "Update booking",
                            "Cancel booking", "Rate a trip", "Receipt"]):
        mine = db.bookings(customer_id=user.user_id)
        if option == "Book a taxi":
            print(db.create_booking(user.user_id, *ask_trip())[1])
            continue
        show(mine)
        if option == "View bookings" or not mine:
            continue
        booking_id = ask("Booking ID")[0].upper()
        if booking_id not in [b.booking_id for b in mine]:
            print("Booking not found.")
        elif option == "Update booking":
            print(db.update_booking(booking_id, user.user_id, *ask_trip())[1])
        elif option == "Cancel booking":
            print(db.cancel_booking(booking_id, user.user_id)[1])
        elif option == "Rate a trip":
            stars = ask("Stars 1-5")[0]
            print(db.rate_booking(booking_id, user.user_id,
                                  int(stars) if stars.isdigit() else 0)[1])
        else:
            print(db.receipt(booking_id))


def driver_menu(db, user):
    while option := choose(f"Driver: {user.name}",
                           ["Upcoming trips", "Start / complete a trip",
                            "Toggle duty", "Earnings"]):
        user = db.user(user.user_id)
        upcoming = [b for b in db.bookings(driver_id=user.user_id)
                    if b.status in (STATUS_CONFIRMED, STATUS_PROGRESS)]
        if user.status == ACCOUNT_PENDING:
            print("Your application is awaiting approval.")
        elif option == "Toggle duty":
            print(db.set_duty(user.user_id, not user.on_duty)[1])
        elif option == "Earnings":
            print(f"Earnings: Rs {db.driver_earnings(user.user_id)}")
        else:
            show(upcoming)
            if option == "Start / complete a trip" and upcoming:
                print(db.advance_trip(ask("Booking ID")[0].upper(), user.user_id)[1])


def admin_menu(db, user):
    while option := choose("Administrator",
                           ["View all bookings", "Assign a driver", "Auto-assign all",
                            "Approve or suspend a driver"]):
        if option == "View all bookings":
            show(db.bookings())
        elif option == "Auto-assign all":
            print(db.auto_assign()[1])
        elif option == "Assign a driver":
            show(db.bookings())
            booking_id = ask("Booking ID")[0].upper()
            free = db.available_drivers(booking_id)
            if not free:
                print("No suitable driver is free for that booking.")
                continue
            for d in free:
                print(f"  {d.user_id} - {d.name} ({d.vehicle_type})")
            print(db.assign_driver(booking_id, ask("Driver ID")[0].upper())[1])
        else:
            for d in db.users(ROLE_DRIVER):
                print(f"{d.user_id} - {d.name} - {d.status}")
            driver_id = ask("Driver ID")[0].upper()
            action = choose("Action", ["Approve", "Suspend"])
            if action:
                status = ACCOUNT_ACTIVE if action == "Approve" else ACCOUNT_SUSPENDED
                print(db.set_account_status(driver_id, status)[1])


def main():
    db = TaxiSystemManager()
    menus = {ROLE_CUSTOMER: customer_menu, ROLE_DRIVER: driver_menu, ROLE_ADMIN: admin_menu}
    try:
        while option := choose("MakeIt Taxi (0 to exit)",
                               ["Log in", "Register as passenger", "Register as driver"]):
            if option == "Log in":
                role = choose("Log in as", list(ROLES))
                if role:
                    user = db.authenticate(*ask("Username", "Password"), role)
                    if user:
                        menus[role](db, user)
                    else:
                        print("Invalid login or suspended account.")
            elif option == "Register as passenger":
                print(db.register_customer(*ask("Username", "Password (6+)", "Full name",
                                                "Address", "Phone", "Email"))[1])
            else:
                print(db.register_driver(*ask(
                    "Username", "Password (6+)", "Full name", "Phone", "Email",
                    "Licence number", "Vehicle (Standard/Premium/XL)", "Plate number"))[1])
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        db.close()
        print("Data saved. Goodbye!")


if __name__ == "__main__":
    main()
