"""Driver portal."""

import tkinter as tk

from models import *
from theme import *

COLS = (("ID", 55), ("Date", 90), ("Time", 55), ("Passenger", 110), ("Phone", 100),
        ("Pickup", 115), ("Drop-off", 115), ("Note", 110), ("Fare (Rs)", 70), ("Status", 90))


class DriverPages:
    def driver_portal(self):
        self.portal(f"Driver  •  {self.user.plate_no}",
                    {"Dashboard": self.driver_dashboard, "Upcoming Trips": self.driver_upcoming,
                     "Trip History": self.driver_history, "My Account": self.driver_account})

    def driver_rows(self, statuses):
        rows = []
        for b in self.db.bookings(driver_id=self.user.user_id):
            if b.status in statuses:
                rider = self.db.user(b.customer_id)
                rows.append((b.booking_id, (b.booking_id, b.date, b.time, rider.name, rider.phone,
                                            b.pickup, b.dropoff, b.notes or "-", b.fare,
                                            b.status), b.status))
        return rows

    def driver_dashboard(self):
        self.user = self.db.user(self.user.user_id)
        self.title(f"Driver Dashboard — {self.user.name}",
                   f"{self.user.vehicle_type}  •  Licence {self.user.license_no}")
        if self.user.status == ACCOUNT_PENDING:
            card = box(self.content, padx=24, pady=20)
            card.pack(fill="x")
            label(card, "Application under review", 14, True, fg=ORANGE, anchor="w")
            label(card, "An administrator must approve your account before you receive trips.",
                  anchor="w", pady=(4, 0))
            return
        rating = self.db.driver_rating(self.user.user_id)
        upcoming = self.driver_rows((STATUS_CONFIRMED, STATUS_PROGRESS))
        self.stats(("UPCOMING TRIPS", len(upcoming), GREEN),
                   ("MY EARNINGS (80%)", f"Rs {self.db.driver_earnings(self.user.user_id)}", ORANGE),
                   ("RATING", f"{rating} ★" if rating else "New", GOLD),
                   ("AVAILABILITY", "On duty" if self.user.on_duty else "Off duty",
                    GREEN if self.user.on_duty else RED))
        button(self.content, "Go Off Duty" if self.user.on_duty else "Go On Duty",
               lambda: self.report(self.db.set_duty(self.user.user_id, not self.user.on_duty),
                                   lambda: self.open("Dashboard")),
               bg=DARK, fg=GOLD, active="#444444", padx=18, pady=7).pack(anchor="w",
                                                                         pady=(0, 14))
        self.trip_table(upcoming, "Dashboard", 9)

    def trip_table(self, rows, page, height):
        tree = self.table(self.content, COLS, rows, height)

        def advance():
            booking_id = self.selected(tree)
            if booking_id:
                self.report(self.db.advance_trip(booking_id, self.user.user_id),
                            lambda: self.open(page))

        button(self.content, "Start / Complete Selected Trip", advance,
               padx=18, pady=8).pack(anchor="w", pady=(12, 0))

    def driver_upcoming(self):
        self.title("Upcoming Trips", "Select a trip to start it, then again to complete it")
        self.trip_table(self.driver_rows((STATUS_CONFIRMED, STATUS_PROGRESS)),
                        "Upcoming Trips", 14)

    def driver_history(self):
        self.title("Trip History", "Your completed journeys")
        self.table(self.content, COLS, self.driver_rows((STATUS_COMPLETED,)), 16)

    def driver_account(self):
        self.user = self.db.user(self.user.user_id)
        self.title("My Account", f"Driver ID {self.user.user_id}  •  {self.user.status}")
        card = box(self.content, padx=28, pady=20)
        card.pack(fill="x")
        for text, value in (("Licence", self.user.license_no), ("Vehicle", self.user.vehicle_type),
                            ("Plate", self.user.plate_no), ("Phone", self.user.phone),
                            ("Email", self.user.email or "-")):
            row = tk.Frame(card, bg=WHITE)
            row.pack(fill="x", pady=5)
            label(row, text, 10, True, fg=MUTED, width=14, side="left")
            label(row, value, side="left")
        button(card, "Change Password", self.password_popup, padx=18,
               pady=8).pack(anchor="w", pady=(14, 0))
