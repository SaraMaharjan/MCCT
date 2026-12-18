"""Graphical interface: login, sign-up and the shared dashboard layout."""

import tkinter as tk
from tkinter import messagebox

from admin_ui import AdminPages
from customer_ui import CustomerPages
from database import TaxiSystemManager
from driver_ui import DriverPages
from models import *
from theme import *


class TaxiBookingApp(CustomerPages, DriverPages, AdminPages):
    def __init__(self, root, db=None):
        self.root = root
        root.title("MakeIt Taxi Booking System")
        root.geometry("1200x760")
        root.minsize(1100, 720)
        root.configure(bg=CREAM)
        self.db = db or TaxiSystemManager()
        setup_style()
        self.show_login()

    # ---------- shared helpers ----------
    def clear(self, parent):
        for widget in parent.winfo_children():
            widget.destroy()

    def title(self, text, subtitle="", below=14):
        label(self.content, text, 20, True, bg=CREAM, anchor="w")
        label(self.content, subtitle, 9, bg=CREAM, fg=MUTED, anchor="w", pady=(0, below))

    def stats(self, *cards):
        row = tk.Frame(self.content, bg=CREAM)
        row.pack(fill="x", pady=(0, 14))
        for i, (title, value, *color) in enumerate(cards):
            card = box(row)
            card.pack(side="left", fill="both", expand=True, padx=(0 if i == 0 else 10, 0))
            tk.Frame(card, bg=color[0] if color else GOLD, height=4).pack(fill="x")
            label(card, title, 8, True, fg=MUTED, anchor="w", padx=16, pady=(10, 0))
            label(card, value, 19, True, anchor="w", padx=16, pady=(2, 10))

    def table(self, parent, columns, rows, height=10):
        """columns: (heading, width) pairs. rows: (id, values, status) tuples."""
        keys = [str(i) for i in range(len(columns))]
        frame = box(parent)
        frame.pack(fill="both", expand=True)
        tree = ttk.Treeview(frame, columns=keys, show="headings", height=height)
        for key, (heading, width) in zip(keys, columns):
            tree.heading(key, text=heading)
            tree.column(key, width=width, minwidth=40, anchor="center")
        for status, color in STATUS_COLORS.items():
            tree.tag_configure(status, background=color)
        bar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        self.fill(tree, rows)
        return tree

    def fill(self, tree, rows):
        tree.delete(*tree.get_children())
        for row_id, values, status in rows:
            tree.insert("", "end", iid=row_id, values=values, tags=(status,))

    def selected(self, tree, warning="Please select a row first."):
        if not tree.selection():
            messagebox.showwarning("Nothing Selected", warning)
            return None
        return tree.selection()[0]

    def report(self, result, then=None):
        """Show the (ok, message) returned by the database layer."""
        ok, message = result
        (messagebox.showinfo if ok else messagebox.showerror)(
            "Done" if ok else "Not Allowed", message)
        if ok and then:
            then()
        return ok

    def popup(self, heading, size):
        window = tk.Toplevel(self.root)
        window.title(heading)
        window.geometry(size)
        window.configure(bg=WHITE)
        window.transient(self.root)
        label(window, heading, 14, True, anchor="w", padx=22, pady=(16, 8))
        return window

    def password_popup(self):
        window = self.popup("Change Password", "360x260")
        inputs = []
        for text in ("Current password", "New password (6+ characters)"):
            label(window, text, 9, True, anchor="w", padx=22)
            inputs.append(entry(window, show="•", fill="x", padx=22, pady=(2, 10)))
        button(window, "Save", lambda: self.report(self.db.change_password(
            self.user.user_id, inputs[0].get(), inputs[1].get()), window.destroy),
            pady=7).pack(fill="x", padx=22, pady=8)

    # ---------- dashboard layout ----------
    def portal(self, role_title, pages):
        """Build the sidebar and content area. `pages` maps menu text to a page method."""
        self.clear(self.root)
        side = box(self.root, YELLOW, width=230)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        self.content = tk.Frame(self.root, bg=CREAM)
        self.content.pack(side="right", fill="both", expand=True, padx=26, pady=20)

        label(side, "MAKEIT", bg=YELLOW, face=("Georgia", 20, "bold italic"), pady=(22, 0))
        label(side, "FAST & SAFE TAXI", 8, True, YELLOW, MUTED, pady=(0, 10))
        checker(side, square=8).pack(fill="x", pady=(0, 18))
        avatar = tk.Canvas(side, width=64, height=64, bg=YELLOW, highlightthickness=0)
        avatar.create_oval(4, 4, 60, 60, fill=GOLD, outline=OUTLINE, width=2)
        initials = "".join(part[0].upper() for part in self.user.name.split()[:2]) or "U"
        avatar.create_text(32, 32, text=initials, font=font(16, True), fill=DARK)
        avatar.pack()
        label(side, self.user.name, 11, True, YELLOW, pady=(8, 0))
        label(side, role_title, 9, bg=YELLOW, fg=MUTED, pady=(0, 18))

        menu = dict(anchor="w", padx=18, pady=9)
        self.nav = {}
        for name, page in pages.items():
            self.nav[name] = button(side, name, lambda n=name: self.open(n),
                                    bg=YELLOW, active=GOLD, **menu)
            self.nav[name].pack(fill="x", padx=14, pady=2)
        button(side, "Log Out", self.show_login, bg=YELLOW, fg=RED, active=PINK,
               **menu).pack(side="bottom", fill="x", padx=14, pady=18)
        self.pages = pages
        self.open(next(iter(pages)))

    def open(self, name):
        for key, widget in self.nav.items():
            widget.base = GOLD if key == name else YELLOW
            widget.configure(bg=widget.base)
        self.clear(self.content)
        self.pages[name]()

    # ---------- login and sign-up ----------
    def auth_card(self, title, subtitle, width=420):
        self.clear(self.root)
        self.user = None
        left = tk.Frame(self.root, bg=YELLOW, width=460)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        checker(left).pack(side="bottom", fill="x")
        brand = tk.Frame(left, bg=YELLOW)
        brand.place(relx=0.5, rely=0.47, anchor="center")
        taxi_icon(brand).pack()
        label(brand, "MAKEIT", bg=YELLOW, face=("Georgia", 36, "bold italic"))
        label(brand, "FAST  &  SAFE", 12, True, YELLOW, MUTED, pady=(4, 14))
        label(brand, "Reliable taxi booking", bg=YELLOW, fg=MUTED)
        label(brand, "Book your safe trip now with verified drivers!", 9, True, YELLOW,
              pady=(18, 0))
        right = tk.Frame(self.root, bg=CREAM)
        right.pack(side="right", fill="both", expand=True)
        card = box(right, padx=34, pady=22)
        card.place(relx=0.5, rely=0.5, anchor="center", width=width)
        label(card, title, 20, True, anchor="w")
        label(card, subtitle, 9, fg=MUTED, anchor="w", pady=(2, 14))
        return card

    def show_login(self):
        card = self.auth_card("Log In", "Access your Passenger, Driver or Admin portal")
        label(card, "Role", 9, True, anchor="w")
        role = combo(card, ROLES, ROLE_CUSTOMER, fill="x", pady=(4, 12))
        label(card, "Username", 9, True, anchor="w")
        username = entry(card, fill="x", pady=(4, 12))
        label(card, "Password", 9, True, anchor="w")
        password = entry(card, show="•", fill="x", pady=(4, 18))

        def login(_=None):
            user = self.db.authenticate(username.get().strip(), password.get(), role.get())
            if not user:
                messagebox.showerror("Login Failed",
                                     "Invalid username, password or role, or account suspended.")
                return
            self.user = user
            {ROLE_CUSTOMER: self.customer_portal, ROLE_DRIVER: self.driver_portal,
             ROLE_ADMIN: self.admin_portal}[role.get()]()

        for widget in (username, password):
            widget.bind("<Return>", login)
        button(card, "Log In", login, 11, pady=8).pack(fill="x", pady=(0, 10))
        button(card, "Sign up as a Passenger", lambda: self.show_register(ROLE_CUSTOMER),
               bold=False, bg=CREAM, active=BORDER, pady=7).pack(fill="x", pady=(0, 8))
        button(card, "Drive with us: Sign up as a Driver",
               lambda: self.show_register(ROLE_DRIVER), bg=DARK, fg=GOLD, active="#444444",
               pady=7).pack(fill="x")
        username.focus_set()

    def show_register(self, role):
        is_driver = role == ROLE_DRIVER
        card = self.auth_card("Driver Application" if is_driver else "Create Account",
                              "An admin reviews each driver before the first trip" if is_driver
                              else "Register as a new MakeIt passenger", 520)
        spec = [("name", "Full Name"), ("username", "Username"), ("password", "Password"),
                ("phone", "Phone Number"), ("email", "Email Address")]
        spec += ([("license_no", "Licence Number"), ("vehicle_type", "Vehicle Type"),
                  ("plate_no", "Vehicle Plate Number")] if is_driver
                 else [("address", "Home Address")])
        grid = tk.Frame(card, bg=WHITE)
        grid.pack(fill="x")
        grid.columnconfigure((0, 1), weight=1, uniform="col")
        inputs = {}
        for i, (key, text) in enumerate(spec):
            cell = tk.Frame(grid, bg=WHITE)
            cell.grid(row=i // 2, column=i % 2, sticky="ew", padx=5, pady=4)
            label(cell, text, 8, True, anchor="w")
            if key == "vehicle_type":
                inputs[key] = combo(cell, VEHICLES, "Standard", fill="x")
            else:
                inputs[key] = entry(cell, show="•" if key == "password" else "", fill="x")

        def register():
            values = {key: widget.get().strip() for key, widget in inputs.items()}
            save = self.db.register_driver if is_driver else self.db.register_customer
            self.report(save(**values), self.show_login)

        button(card, "Submit Application" if is_driver else "Sign Up", register,
               pady=8).pack(fill="x", padx=5, pady=(12, 6))
        button(card, "Back to Login", self.show_login, 9, False, CREAM, active=BORDER,
               pady=6).pack(fill="x", padx=5)


if __name__ == "__main__":
    window = tk.Tk()
    app = TaxiBookingApp(window)
    window.mainloop()
