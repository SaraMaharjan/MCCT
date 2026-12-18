"""Administrator portal."""

import tkinter as tk
from tkinter import filedialog, messagebox

from models import *
from theme import *

COLS = (("ID", 55), ("Date", 90), ("Time", 55), ("Customer", 115), ("Pickup", 120),
        ("Drop-off", 120), ("Vehicle", 75), ("Fare", 60), ("Driver", 120), ("Status", 90))


class AdminPages:
    def admin_portal(self):
        self.portal("System Administrator", {"Dashboard": self.admin_dashboard,
                                             "Manage & Assign": self.admin_manage,
                                             "Drivers": self.admin_drivers,
                                             "Passengers": self.admin_passengers})

    def admin_rows(self, status="All", search=""):
        rows = []
        for b in self.db.bookings():
            rider, driver = self.db.user(b.customer_id), self.db.user(b.driver_id)
            values = (b.booking_id, b.date, b.time, rider.name, b.pickup, b.dropoff,
                      b.vehicle_type, b.fare, driver.name if driver else UNASSIGNED, b.status)
            if status in ("All", b.status) and search.lower() in " ".join(map(str, values)).lower():
                rows.append((b.booking_id, values, b.status))
        return rows

    def admin_dashboard(self):
        self.title("Admin Overview", "Live picture of the whole fleet")
        bookings, drivers = self.db.bookings(), self.db.users(ROLE_DRIVER)
        waiting = sum(d.status == ACCOUNT_PENDING for d in drivers)
        self.stats(("PASSENGERS", len(self.db.users(ROLE_CUSTOMER))),
                   ("DRIVERS ON DUTY", sum(d.on_duty and d.status == ACCOUNT_ACTIVE
                                           for d in drivers), GREEN),
                   ("PENDING BOOKINGS", sum(b.status == STATUS_PENDING for b in bookings), ORANGE),
                   ("APPLICATIONS", waiting, RED), ("REVENUE", f"Rs {self.db.revenue()}", BLUE))
        card = box(self.content, padx=20, pady=14)
        card.pack(fill="x", pady=(0, 14))
        label(card, "Bookings by status", 11, True, anchor="w")
        counts = {s: sum(b.status == s for b in bookings) for s in STATUSES}
        chart = tk.Canvas(card, height=160, bg=WHITE, highlightthickness=0)
        chart.pack(fill="x", pady=(6, 0))
        colors = (ORANGE, GREEN, BLUE, DARK, RED)
        for i, ((status, count), color) in enumerate(zip(counts.items(), colors)):
            y = 6 + i * 30
            chart.create_text(0, y + 9, text=status, anchor="w", font=font(9))
            length = 600 * count / max(max(counts.values()), 1)
            chart.create_rectangle(100, y, 100 + length, y + 18, fill=color, outline="")
            chart.create_text(108 + length, y + 9, text=count, anchor="w", font=font(9, True))
        button(self.content, "Go to Dispatch", lambda: self.open("Manage & Assign"),
               padx=20, pady=8).pack(anchor="w")

    def admin_manage(self):
        self.title("Manage Bookings & Driver Dispatch",
                   "Select a booking: only drivers who are free and suitable are listed", 8)
        filters = tk.Frame(self.content, bg=CREAM)
        filters.pack(fill="x", pady=(0, 8))
        label(filters, "Status", 9, True, CREAM, side="left", padx=(0, 6))
        status = combo(filters, ("All",) + STATUSES, "All", width=12, side="left")
        label(filters, "Search", 9, True, CREAM, side="left", padx=(14, 6))
        search = entry(filters, width=28, side="left")
        tree = self.table(self.content, COLS, self.admin_rows(), 12)
        bar = box(self.content, padx=14, pady=10)
        bar.pack(fill="x", pady=(10, 0))
        label(bar, "Driver", 10, True, side="left", padx=(0, 8))
        driver = combo(bar, [], width=34, side="left", padx=(0, 10))

        def refresh(_=None):
            self.fill(tree, self.admin_rows(status.get(), search.get().strip()))
            driver.config(values=[])
            driver.set("")

        def on_select(_=None):
            if tree.selection():
                free = self.db.available_drivers(tree.selection()[0])
                options = [f"{d.user_id} - {d.name} ({d.vehicle_type})" for d in free]
                driver.config(values=options)
                driver.set(options[0] if options else "No suitable driver free")

        status.bind("<<ComboboxSelected>>", refresh)
        search.bind("<KeyRelease>", refresh)
        tree.bind("<<TreeviewSelect>>", on_select)

        def assign():
            booking_id = self.selected(tree, "Select a booking row above first.")
            if booking_id:
                self.report(self.db.assign_driver(booking_id, driver.get().split(" - ")[0]),
                            refresh)

        def act(action):
            booking_id = self.selected(tree)
            if booking_id and messagebox.askyesno("Please confirm", f"Apply to {booking_id}?"):
                self.report(action(booking_id), refresh)

        def export():
            path = filedialog.asksaveasfilename(initialfile="bookings.csv",
                                                defaultextension=".csv")
            if path:
                self.report(self.db.export_csv(path))

        button(bar, "Assign", assign, padx=16, pady=6).pack(side="left")
        for text, command in (
                ("Export CSV", export),
                ("Cancel", lambda: act(self.db.cancel_booking)),
                ("Unassign", lambda: act(self.db.unassign_driver)),
                ("Auto-Assign All", lambda: self.report(self.db.auto_assign(), refresh))):
            button(bar, text, command, bg=CREAM, active=BORDER, padx=12,
                   pady=6).pack(side="right", padx=(8, 0))

    def account_page(self, role, columns, make_row, actions):
        def rows():
            return [(u.user_id, make_row(u), u.status) for u in self.db.users(role)]

        tree = self.table(self.content, columns, rows(), 14)
        bar = tk.Frame(self.content, bg=CREAM)
        bar.pack(fill="x", pady=(12, 0))

        def change(status):
            user_id = self.selected(tree)
            if user_id:
                self.report(self.db.set_account_status(user_id, status),
                            lambda: self.fill(tree, rows()))

        for text, status, color, active in actions:
            button(bar, text, lambda s=status: change(s), bg=color, active=active,
                   padx=18, pady=8).pack(side="left", padx=(0, 10))

    def admin_drivers(self):
        self.title("Driver Management", "Approve applications and manage the fleet")
        columns = (("ID", 45), ("Name", 130), ("Phone", 95), ("Licence", 80), ("Vehicle", 75),
                   ("Plate", 110), ("Rating", 60), ("Earned", 70), ("Account", 120))
        self.account_page(
            ROLE_DRIVER, columns,
            lambda d: (d.user_id, d.name, d.phone, d.license_no, d.vehicle_type, d.plate_no,
                       self.db.driver_rating(d.user_id) or "-",
                       self.db.driver_earnings(d.user_id), d.status),
            (("Approve / Reactivate", ACCOUNT_ACTIVE, GOLD, HOVER),
             ("Suspend / Reject", ACCOUNT_SUSPENDED, PINK, "#EDBBAA")))

    def admin_passengers(self):
        self.title("Passengers", "Registered customer accounts")
        columns = (("ID", 45), ("Name", 140), ("Phone", 100), ("Email", 170),
                   ("Address", 150), ("Trips", 50), ("Account", 90))
        self.account_page(
            ROLE_CUSTOMER, columns,
            lambda c: (c.user_id, c.name, c.phone, c.email, c.address,
                       len(self.db.bookings(customer_id=c.user_id)), c.status),
            (("Reactivate", ACCOUNT_ACTIVE, GOLD, HOVER),
             ("Suspend", ACCOUNT_SUSPENDED, PINK, "#EDBBAA")))
