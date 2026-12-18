"""Passenger portal."""

import tkinter as tk
from datetime import timedelta
from tkinter import filedialog, messagebox

from database import estimate_trip
from models import *
from theme import *

TRIP_COLS = (("ID", 55), ("Date", 90), ("Time", 55), ("Pickup", 120), ("Drop-off", 120),
             ("Vehicle", 75), ("Fare (Rs)", 70), ("Driver", 120), ("Status", 90))


class CustomerPages:
    def customer_portal(self):
        self.portal("Passenger", {"Dashboard": self.customer_dashboard,
                                  "Book a Ride": self.book_ride,
                                  "My Bookings": self.my_bookings,
                                  "My Profile": self.customer_profile})

    def customer_rows(self, bookings):
        rows = []
        for b in bookings:
            driver = self.db.user(b.driver_id)
            rows.append((b.booking_id, (b.booking_id, b.date, b.time, b.pickup, b.dropoff,
                                        b.vehicle_type, b.fare,
                                        driver.name if driver else "-", b.status), b.status))
        return rows

    def customer_dashboard(self):
        self.title(f"Welcome back, {self.user.name}!", "Here is your travel summary")
        trips = self.db.bookings(customer_id=self.user.user_id)
        active = [b for b in trips if b.status in (STATUS_PENDING, STATUS_CONFIRMED,
                                                   STATUS_PROGRESS)]
        spent = sum(b.fare for b in trips if b.status == STATUS_COMPLETED)
        self.stats(("TOTAL BOOKINGS", len(trips)), ("UPCOMING / ACTIVE", len(active), GREEN),
                   ("COMPLETED", sum(b.status == STATUS_COMPLETED for b in trips), BLUE),
                   ("TOTAL SPENT", f"Rs {spent}", ORANGE))
        hero = box(self.content, DARK, padx=20, pady=14)
        hero.pack(fill="x", pady=(0, 14))
        button(hero, "Book a Ride", lambda: self.open("Book a Ride"),
               padx=20, pady=8).pack(side="right")
        if active:
            b = active[0]
            driver = self.db.user(b.driver_id)
            label(hero, f"NEXT RIDE  •  {b.status.upper()}", 8, True, DARK, GOLD, anchor="w")
            label(hero, f"{b.pickup}  →  {b.dropoff}", 14, True, DARK, WHITE, anchor="w")
            who = (f"{driver.name}, {driver.plate_no}, {driver.phone}" if driver
                   else "waiting for a driver")
            label(hero, f"{b.date} at {b.time}  •  {who}", 9, bg=DARK, fg=BORDER, anchor="w")
        else:
            label(hero, "Where to next?", 14, True, DARK, WHITE, anchor="w")
            label(hero, "You have no upcoming rides.", 9, bg=DARK, fg=BORDER, anchor="w")
        label(self.content, "Ride History", 12, True, CREAM, anchor="w", pady=(0, 6))
        self.table(self.content, TRIP_COLS, self.customer_rows(reversed(trips)), 6)

    def trip_form(self, parent, booking=None):
        """Trip inputs shared by the booking page and the edit window."""
        soon = self.db.clock() + timedelta(days=1)
        b = booking or Booking("", "", "", "", f"{soon:%Y-%m-%d}", f"{soon:%H}:00")
        parent.columnconfigure((0, 1), weight=1, uniform="col")
        widgets = {}
        spec = (("pickup", "Pickup location", 0, 0, 2), ("dropoff", "Drop-off location", 1, 0, 2),
                ("date", "Date (YYYY-MM-DD)", 2, 0, 1), ("time", "Time (HH:MM)", 2, 1, 1),
                ("vehicle_type", "Vehicle", 3, 0, 1), ("passengers", "Passengers", 3, 1, 1),
                ("payment", "Payment", 4, 0, 1), ("notes", "Note for driver", 4, 1, 1))
        for key, text, row, column, span in spec:
            cell = tk.Frame(parent, bg=WHITE)
            cell.grid(row=row, column=column, columnspan=span, sticky="ew", padx=5, pady=3)
            label(cell, text, 8, True, anchor="w")
            value = getattr(b, key)
            if key in ("pickup", "dropoff"):
                widgets[key] = combo(cell, PLACES, value, editable=True, fill="x")
            elif key == "vehicle_type":
                widgets[key] = combo(cell, VEHICLES, value, width=10, fill="x")
            elif key == "payment":
                widgets[key] = combo(cell, PAYMENTS, value, width=10, fill="x")
            elif key == "passengers":
                widgets[key] = combo(cell, range(1, 8), value, width=10, fill="x")
            else:
                widgets[key] = entry(cell, value, width=12, fill="x")
        return widgets

    def draw_map(self, canvas, pickup, dropoff):
        """Simple schematic map of the known places with the chosen route."""
        canvas.delete("all")
        width, height = max(canvas.winfo_width(), 300), max(canvas.winfo_height(), 250)
        lats, lons = zip(*PLACES.values())

        def point(name):
            lat, lon = PLACES[name]
            return (30 + (lon - min(lons)) / (max(lons) - min(lons)) * (width - 100),
                    25 + (max(lats) - lat) / (max(lats) - min(lats)) * (height - 50))

        for x in range(0, width, 40):
            canvas.create_line(x, 0, x, height, fill="#F3ECD0")
        for y in range(0, height, 40):
            canvas.create_line(0, y, width, y, fill="#F3ECD0")
        if pickup in PLACES and dropoff in PLACES:
            canvas.create_line(*point(pickup), *point(dropoff), fill=DARK, width=3, dash=(6, 4))
        for name in PLACES:
            x, y = point(name)
            color = GREEN if name == pickup else RED if name == dropoff else OUTLINE
            size = 7 if name in (pickup, dropoff) else 3
            canvas.create_oval(x - size, y - size, x + size, y + size, fill=color, outline="")
            canvas.create_text(x + 9, y, text=name, anchor="w",
                               font=font(8, size == 7), fill=DARK if size == 7 else MUTED)

    def book_ride(self):
        self.title("Book Your Ride", "See the fare before you confirm")
        body = tk.Frame(self.content, bg=CREAM)
        body.pack(fill="both", expand=True)
        card = box(body, padx=16, pady=14, width=390)
        card.pack(side="left", fill="y")
        form = tk.Frame(card, bg=WHITE)
        form.pack(fill="x")
        inputs = self.trip_form(form)

        right = tk.Frame(body, bg=CREAM)
        right.pack(side="right", fill="both", expand=True, padx=(14, 0))
        map_card = box(right)
        map_card.pack(fill="both", expand=True)
        canvas = tk.Canvas(map_card, bg=WHITE, highlightthickness=0, height=320)
        canvas.pack(fill="both", expand=True)
        fare_card = box(right, DARK, padx=18, pady=10)
        fare_card.pack(fill="x", pady=(10, 0))
        fare = label(fare_card, "", 18, True, DARK, GOLD, anchor="w")
        detail = label(fare_card, "", 9, bg=DARK, fg=BORDER, anchor="w")

        def refresh(_=None):
            pickup, dropoff = inputs["pickup"].get().strip(), inputs["dropoff"].get().strip()
            self.draw_map(canvas, pickup, dropoff)
            if pickup and dropoff and pickup != dropoff:
                km, price = estimate_trip(pickup, dropoff, inputs["vehicle_type"].get())
                known = pickup in PLACES and dropoff in PLACES
                fare.config(text=f"Rs {price}")
                detail.config(text=f"About {km} km" if known else
                              "Custom address: estimated as a 5 km trip")
            else:
                fare.config(text="Rs --")
                detail.config(text="Choose a pickup and drop-off to see your fare")

        for key in ("pickup", "dropoff", "vehicle_type"):
            inputs[key].bind("<<ComboboxSelected>>", refresh)
            inputs[key].bind("<KeyRelease>", refresh)
        canvas.bind("<Configure>", refresh)

        def submit():
            values = {k: w.get().strip() for k, w in inputs.items()}
            self.report(self.db.create_booking(self.user.user_id, **values),
                        lambda: self.open("My Bookings"))

        button(card, "Confirm Booking", submit, 11, pady=9).pack(fill="x", padx=5, pady=(12, 0))
        refresh()

    def my_bookings(self):
        self.title("My Bookings", "Edit, cancel, rate your driver or save a receipt")
        uid = self.user.user_id

        def rows():
            return self.customer_rows(self.db.bookings(customer_id=uid))

        tree = self.table(self.content, TRIP_COLS, rows(), 14)
        bar = tk.Frame(self.content, bg=CREAM)
        bar.pack(fill="x", pady=(12, 0))

        def refresh():
            self.fill(tree, rows())

        def edit():
            booking_id = self.selected(tree)
            if booking_id:
                self.edit_popup(self.db.booking(booking_id), refresh)

        def cancel():
            booking_id = self.selected(tree)
            if booking_id and messagebox.askyesno("Confirm Cancel", f"Cancel {booking_id}?"):
                self.report(self.db.cancel_booking(booking_id, uid), refresh)

        def rate():
            booking_id = self.selected(tree)
            if not booking_id:
                return
            window = self.popup(f"Rate trip {booking_id}", "340x150")
            stars = tk.Frame(window, bg=WHITE)
            stars.pack()
            for n in range(1, 6):
                button(stars, f"{n} ★", lambda n=n: (window.destroy(), self.report(
                    self.db.rate_booking(booking_id, uid, n), refresh)),
                    padx=8, pady=8).pack(side="left", padx=3)

        def receipt():
            booking_id = self.selected(tree)
            if not booking_id:
                return
            text = self.db.receipt(booking_id)
            window = self.popup("Receipt", "430x380")
            label(window, text, face=("Courier", 10), anchor="w", padx=22)

            def save():
                path = filedialog.asksaveasfilename(initialfile=f"receipt_{booking_id}.txt",
                                                    defaultextension=".txt", parent=window)
                if path:
                    with open(path, "w", encoding="utf-8") as file:
                        file.write(text)

            button(window, "Save as Text File", save, pady=7).pack(fill="x", padx=22, pady=14)

        for text, command in (("Edit Ride", edit), ("Rate Driver", rate), ("Receipt", receipt)):
            button(bar, text, command, padx=18, pady=8).pack(side="left", padx=(0, 10))
        button(bar, "Cancel Ride", cancel, bg=RED, fg=WHITE, active="#C0413D",
               padx=18, pady=8).pack(side="right")

    def edit_popup(self, booking, on_saved):
        window = self.popup(f"Edit Booking {booking.booking_id}", "460x440")
        form = tk.Frame(window, bg=WHITE)
        form.pack(fill="x", padx=16)
        inputs = self.trip_form(form, booking)

        def save():
            values = {k: w.get().strip() for k, w in inputs.items()}
            self.report(self.db.update_booking(booking.booking_id, self.user.user_id, **values),
                        lambda: (window.destroy(), on_saved()))

        button(window, "Save Changes", save, pady=8).pack(fill="x", padx=21, pady=16)

    def customer_profile(self):
        self.title("My Profile", f"Passenger ID {self.user.user_id}")
        card = box(self.content, padx=28, pady=20)
        card.pack(fill="x")
        inputs = {}
        for key, text in (("name", "Full Name"), ("phone", "Phone Number"),
                          ("email", "Email"), ("address", "Address")):
            label(card, text, 9, True, anchor="w")
            inputs[key] = entry(card, getattr(self.user, key), fill="x", pady=(2, 10))

        def save():
            values = {k: w.get().strip() for k, w in inputs.items()}
            if self.report(self.db.update_profile(self.user.user_id, **values)):
                self.user = self.db.user(self.user.user_id)
                self.customer_portal()

        button(card, "Save Profile", save, padx=20, pady=8).pack(side="left")
        button(card, "Change Password", self.password_popup, bg=CREAM, active=BORDER,
               padx=20, pady=8).pack(side="left", padx=10)
