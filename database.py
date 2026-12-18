"""Database storage (MySQL or SQLite) and all business rules. Used by the GUI and text menu."""

import csv
import hashlib
import math
import os
import re
import sqlite3
from dataclasses import fields
from datetime import datetime, timedelta

from models import *

# "mysql" uses the Docker server below (view it in DBeaver). "sqlite" uses a local file.
BACKEND = "mysql"
DB_CONFIG = dict(host="localhost", port=3306, user="root", password="12345")
DB_NAME = "taxi_booking"
DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "taxi_booking.db")
DRIVER_SHARE = 0.8  # the driver keeps 80% of each fare
MODELS = {ROLE_CUSTOMER: Customer, ROLE_DRIVER: Driver, ROLE_ADMIN: Admin}

# Written so that the same statements work in MySQL and SQLite
SCHEMA = (
    """CREATE TABLE IF NOT EXISTS users (
        user_id VARCHAR(20) PRIMARY KEY, role VARCHAR(10) NOT NULL,
        username VARCHAR(50) NOT NULL, password VARCHAR(200) NOT NULL,
        name VARCHAR(100) NOT NULL, phone VARCHAR(30) DEFAULT '',
        email VARCHAR(100) DEFAULT '', status VARCHAR(30) NOT NULL,
        address VARCHAR(255) DEFAULT '', license_no VARCHAR(50) DEFAULT '',
        vehicle_type VARCHAR(20) DEFAULT 'Standard', plate_no VARCHAR(30) DEFAULT '',
        on_duty INTEGER DEFAULT 1, UNIQUE (role, username))""",
    """CREATE TABLE IF NOT EXISTS ride_bookings (
        booking_id VARCHAR(20) PRIMARY KEY, customer_id VARCHAR(20) NOT NULL,
        pickup VARCHAR(150), dropoff VARCHAR(150), date VARCHAR(10), time VARCHAR(5),
        vehicle_type VARCHAR(20), passengers INTEGER, payment VARCHAR(20), notes VARCHAR(255),
        distance_km DOUBLE, fare INTEGER, driver_id VARCHAR(20), status VARCHAR(30),
        rating INTEGER DEFAULT 0, FOREIGN KEY (customer_id) REFERENCES users(user_id))""",
)

# username, name, licence, vehicle, plate, phone
DEFAULT_DRIVERS = (
    ("driver1", "Durga Shrestha", "LIC-901", "Standard", "BA 2 CHA 4521", "9800000001"),
    ("driver2", "Jung Rana", "LIC-902", "Premium", "BA 3 CHA 1188", "9800000002"),
    ("driver3", "Mina Tamang", "LIC-903", "XL", "BA 4 CHA 7310", "9800000003"),
)


def hash_password(password, salt=None):
    """Store a salted hash, never the password itself."""
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100_000)
    return f"{salt.hex()}${digest.hex()}"


def check_password(password, stored):
    return hash_password(password, bytes.fromhex(stored.split("$")[0])) == stored


def parse_time(date, time):
    """Return a datetime (raises ValueError if the format is wrong)."""
    return datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")


def estimate_trip(pickup, dropoff, vehicle_type):
    """Return (distance_km, fare). Unknown addresses are charged as a 5 km trip."""
    if pickup in PLACES and dropoff in PLACES:
        (lat1, lon1), (lat2, lon2) = PLACES[pickup], PLACES[dropoff]
        x = (lon2 - lon1) * 111.32 * math.cos(math.radians((lat1 + lat2) / 2))
        y = (lat2 - lat1) * 110.57
        distance = round(math.hypot(x, y) * 1.3, 1)  # roads are longer than a straight line
    else:
        distance = 5.0
    base, per_km, _ = VEHICLES[vehicle_type]
    return distance, int(round((base + per_km * distance) / 5) * 5)


def trip_window(booking):
    """Time a driver is busy: travel at 20 km/h plus 15 minutes, never less than 1 hour."""
    start = parse_time(booking.date, booking.time)
    minutes = max(60, booking.distance_km / 20 * 60 + 15)
    return start, start + timedelta(minutes=minutes)


class TaxiSystemManager:
    def __init__(self, path=None, clock=datetime.now):
        """Giving a path (as the tests do) always uses a SQLite file."""
        self.clock = clock
        self.mysql = path is None and BACKEND == "mysql"
        if self.mysql:
            self._connect_mysql()
        else:
            # isolation_level=None saves every change at once
            self.conn = sqlite3.connect(path or DB_FILE, isolation_level=None)
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA foreign_keys = ON")
        for statement in SCHEMA:
            self._run(statement)
        if not self._run("SELECT 1 FROM users LIMIT 1"):
            if self.mysql:
                self._import_old_data()
            self._seed()

    def _connect_mysql(self):
        try:
            import mysql.connector
        except ImportError:
            raise SystemExit("Run: python -m pip install mysql-connector-python")
        try:
            self.conn = mysql.connector.connect(**DB_CONFIG, autocommit=True)
        except mysql.connector.Error as error:
            raise SystemExit(f"Cannot connect to MySQL. Is the Docker container running?\n{error}")
        cursor = self.conn.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME}")
        cursor.close()
        self.conn.database = DB_NAME

    def close(self):
        self.conn.close()

    # ---------- low-level helpers ----------
    def _run(self, sql, *params):
        if not self.mysql:
            return self.conn.execute(sql, params).fetchall()
        cursor = self.conn.cursor(dictionary=True, buffered=True)
        try:
            cursor.execute(sql.replace("?", "%s"), params)  # MySQL uses %s placeholders
            return cursor.fetchall() if cursor.description else []
        finally:
            cursor.close()

    def _update(self, table, key, key_value, **changes):
        assignments = ", ".join(f"{column}=?" for column in changes)
        self._run(f"UPDATE {table} SET {assignments} WHERE {key}=?", *changes.values(), key_value)

    def _next_id(self, table, column, prefix, start):
        row = self._run(f"SELECT MAX(CAST(SUBSTR({column}, 2) AS SIGNED)) AS n FROM {table} "
                        f"WHERE {column} LIKE ?", prefix + "%")
        return f"{prefix}{max(row[0]['n'] or 0, start - 1) + 1}"

    def _add_user(self, role, username, password, name, status=ACCOUNT_ACTIVE,
                  user_id=None, **extra):
        user_id = user_id or self._next_id("users", "user_id", role[0], 1)
        data = dict(user_id=user_id, role=role, username=username,
                    password=hash_password(password), name=name, status=status, **extra)
        self._insert("users", data)
        return user_id

    def _insert(self, table, data):
        self._run(f"INSERT INTO {table} ({', '.join(data)}) VALUES "
                  f"({', '.join('?' * len(data))})", *data.values())

    def _seed(self):
        """Add the default accounts that do not exist yet."""
        def missing(role, username):
            return not self._run("SELECT 1 FROM users WHERE role=? AND username=?",
                                 role, username)

        if missing(ROLE_ADMIN, "admin"):
            self._add_user(ROLE_ADMIN, "admin", "admin123", "System Admin")
        for username, name, lic, vehicle, plate, phone in DEFAULT_DRIVERS:
            if missing(ROLE_DRIVER, username):
                self._add_user(ROLE_DRIVER, username, "pass123", name, license_no=lic,
                               vehicle_type=vehicle, plate_no=plate, phone=phone)

    def _import_old_data(self):
        """Copy rows from the first version's tables. The old tables are not changed."""
        tables = {next(iter(row.values())) for row in self._run("SHOW TABLES")}
        if not {"customers", "drivers", "admins", "bookings"} <= tables:
            return
        self.conn.start_transaction()  # copy everything or nothing
        try:
            for role, table in ((ROLE_CUSTOMER, "customers"), (ROLE_DRIVER, "drivers"),
                                (ROLE_ADMIN, "admins")):
                for row in self._run(f"SELECT * FROM {table}"):
                    extra = {k: row[k] or "" for k in ("address", "phone", "email",
                                                       "license_no") if k in row}
                    for username, _, _, vehicle, plate, phone in DEFAULT_DRIVERS:
                        if role == ROLE_DRIVER and row["username"] == username:
                            extra.update(vehicle_type=vehicle, plate_no=plate, phone=phone)
                    self._add_user(role, row["username"], row["password"], row["name"],
                                   user_id=row["user_id"], **extra)
            for row in self._run("SELECT * FROM bookings"):
                distance, fare = estimate_trip(row["pickup"], row["dropoff"], "Standard")
                self._insert("ride_bookings", dict(
                    row, vehicle_type="Standard", passengers=1, payment="Cash", notes="",
                    distance_km=distance, fare=fare))
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    # ---------- reading ----------
    def users(self, role):
        model = MODELS[role]
        columns = ", ".join(f.name for f in fields(model))
        rows = self._run(f"SELECT {columns} FROM users WHERE role=? "
                         "ORDER BY LENGTH(user_id), user_id", role)
        return [model(**dict(row)) for row in rows]

    def user(self, user_id):
        row = self._run("SELECT role FROM users WHERE user_id=?", user_id)
        return next((u for u in self.users(row[0]["role"]) if u.user_id == user_id),
                    None) if row else None

    def bookings(self, customer_id=None, driver_id=None):
        rows = self._run("SELECT * FROM ride_bookings ORDER BY date, time, booking_id")
        items = [Booking(**dict(row)) for row in rows]
        return [b for b in items
                if (customer_id is None or b.customer_id == customer_id)
                and (driver_id is None or b.driver_id == driver_id)]

    def booking(self, booking_id):
        return next((b for b in self.bookings() if b.booking_id == booking_id), None)

    def driver_rating(self, driver_id):
        scores = [b.rating for b in self.bookings(driver_id=driver_id) if b.rating]
        return round(sum(scores) / len(scores), 1) if scores else None

    def driver_earnings(self, driver_id):
        return int(sum(b.fare for b in self.bookings(driver_id=driver_id)
                       if b.status == STATUS_COMPLETED) * DRIVER_SHARE)

    def revenue(self):
        return sum(b.fare for b in self.bookings() if b.status == STATUS_COMPLETED)

    # ---------- accounts ----------
    def authenticate(self, username, password, role):
        """Return the user, or None. Suspended accounts cannot log in."""
        rows = self._run("SELECT user_id, password, status FROM users "
                         "WHERE role=? AND LOWER(username)=LOWER(?)", role, username)
        if not rows or rows[0]["status"] == ACCOUNT_SUSPENDED:
            return None
        if not check_password(password, rows[0]["password"]):
            return None
        return self.user(rows[0]["user_id"])

    def _check_account(self, role, username, password, name, phone, email):
        if not all((username, password, name, phone, email)):
            return "Please fill in all fields."
        if not re.fullmatch(r"\w{3,20}", username):
            return "Username must be 3-20 letters, numbers or underscores."
        if len(password) < 6:
            return "Password must be at least 6 characters."
        error = self._check_contact(phone, email)
        if error:
            return error
        if self._run("SELECT 1 FROM users WHERE role=? AND LOWER(username)=LOWER(?)",
                     role, username):
            return "Username already exists."

    @staticmethod
    def _check_contact(phone, email):
        if not re.fullmatch(r"\+?\d{7,15}", phone.replace(" ", "").replace("-", "")):
            return "Enter a valid phone number (7-15 digits)."
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            return "Enter a valid email address."

    def register_customer(self, username, password, name, address, phone, email):
        error = self._check_account(ROLE_CUSTOMER, username, password, name, phone, email)
        if error or not address:
            return False, error or "Please fill in all fields."
        new_id = self._add_user(ROLE_CUSTOMER, username, password, name,
                                address=address, phone=phone, email=email)
        return True, f"Registration successful! Your ID is {new_id}."

    def register_driver(self, username, password, name, phone, email,
                        license_no, vehicle_type, plate_no):
        error = self._check_account(ROLE_DRIVER, username, password, name, phone, email)
        if error:
            return False, error
        if not license_no or not plate_no or vehicle_type not in VEHICLES:
            return False, "Licence number, vehicle type and plate number are required."
        if self._run("SELECT 1 FROM users WHERE LOWER(license_no)=LOWER(?)", license_no):
            return False, "That licence number is already registered."
        new_id = self._add_user(ROLE_DRIVER, username, password, name, ACCOUNT_PENDING,
                                phone=phone, email=email, license_no=license_no,
                                vehicle_type=vehicle_type, plate_no=plate_no)
        return True, f"Application sent! Your ID is {new_id}. An admin must approve it."

    def update_profile(self, user_id, name, phone, email, address=""):
        user = self.user(user_id)
        if not user or not name or (isinstance(user, Customer) and not address):
            return False, "Name and address cannot be empty."
        error = self._check_contact(phone, email)
        if error:
            return False, error
        self._update("users", "user_id", user_id, name=name, phone=phone,
                     email=email, address=address)
        return True, "Profile updated."

    def change_password(self, user_id, old, new):
        rows = self._run("SELECT password FROM users WHERE user_id=?", user_id)
        if not rows or not check_password(old, rows[0]["password"]):
            return False, "Current password is incorrect."
        if len(new) < 6:
            return False, "New password must be at least 6 characters."
        self._update("users", "user_id", user_id, password=hash_password(new))
        return True, "Password changed."

    def set_duty(self, driver_id, on_duty):
        self._update("users", "user_id", driver_id, on_duty=int(on_duty))
        return True, "You are now " + ("on duty." if on_duty else "off duty.")

    def set_account_status(self, user_id, status):
        """Admin: approve, suspend or reactivate. Suspending frees the driver's trips."""
        user = self.user(user_id)
        if not user or isinstance(user, Admin):
            return False, "Account cannot be changed."
        if status == ACCOUNT_SUSPENDED:
            if any(b.status == STATUS_PROGRESS for b in self.bookings(driver_id=user_id)):
                return False, "This driver has a trip in progress."
            for b in self.bookings(driver_id=user_id):
                if b.status == STATUS_CONFIRMED:
                    self.unassign_driver(b.booking_id)
        self._update("users", "user_id", user_id, status=status)
        return True, f"{user.name} is now {status}."

    # ---------- bookings ----------
    def _check_trip(self, pickup, dropoff, date, time, vehicle_type, passengers, payment):
        if not pickup or not dropoff:
            return "Pickup and drop-off are required."
        if pickup.lower() == dropoff.lower():
            return "Pickup and drop-off must be different."
        try:
            when = parse_time(date, time)
        except ValueError:
            return "Use YYYY-MM-DD for date and HH:MM (24h) for time."
        if when < self.clock():
            return "Pickup time cannot be in the past."
        if vehicle_type not in VEHICLES or payment not in PAYMENTS:
            return "Choose a valid vehicle type and payment method."
        seats = VEHICLES[vehicle_type][2]
        if not str(passengers).isdigit() or not 1 <= int(passengers) <= seats:
            return f"{vehicle_type} carries 1 to {seats} passengers."

    def _trip_data(self, pickup, dropoff, date, time, vehicle_type, passengers, payment, notes):
        distance, fare = estimate_trip(pickup, dropoff, vehicle_type)
        clean = parse_time(date, time)  # store a zero-padded form so sorting works
        return dict(pickup=pickup, dropoff=dropoff, date=f"{clean:%Y-%m-%d}",
                    time=f"{clean:%H:%M}", vehicle_type=vehicle_type,
                    passengers=int(passengers), payment=payment, notes=notes,
                    distance_km=distance, fare=fare)

    def create_booking(self, customer_id, pickup, dropoff, date, time,
                       vehicle_type="Standard", passengers=1, payment="Cash", notes=""):
        trip = (pickup, dropoff, date, time, vehicle_type, passengers, payment)
        error = self._check_trip(*trip)
        if error:
            return False, error
        data = dict(booking_id=self._next_id("ride_bookings", "booking_id", "B", 101),
                    customer_id=customer_id, driver_id=UNASSIGNED, status=STATUS_PENDING,
                    **self._trip_data(*trip, notes))
        self._insert("ride_bookings", data)
        return True, f"Booking {data['booking_id']} created. Estimated fare Rs {data['fare']}."

    def update_booking(self, booking_id, customer_id, pickup, dropoff, date, time,
                       vehicle_type="Standard", passengers=1, payment="Cash", notes=""):
        booking = self.booking(booking_id)
        if not booking or booking.customer_id != customer_id:
            return False, "Booking not found."
        if booking.status not in (STATUS_PENDING, STATUS_CONFIRMED):
            return False, f"A {booking.status.lower()} booking cannot be edited."
        trip = (pickup, dropoff, date, time, vehicle_type, passengers, payment)
        error = self._check_trip(*trip)
        if error:
            return False, error
        # A changed trip may clash with the driver's other work, so it must be re-assigned
        self._update("ride_bookings", "booking_id", booking_id, driver_id=UNASSIGNED,
                     status=STATUS_PENDING, **self._trip_data(*trip, notes))
        return True, f"Booking {booking_id} updated. It is waiting for a driver."

    def cancel_booking(self, booking_id, customer_id=None):
        booking = self.booking(booking_id)
        if not booking or (customer_id and booking.customer_id != customer_id):
            return False, "Booking not found."
        if booking.status not in (STATUS_PENDING, STATUS_CONFIRMED):
            return False, f"A {booking.status.lower()} booking cannot be cancelled."
        self._update("ride_bookings", "booking_id", booking_id,
                     status=STATUS_CANCELLED, driver_id=UNASSIGNED)
        return True, f"Booking {booking_id} cancelled."

    def rate_booking(self, booking_id, customer_id, stars):
        booking = self.booking(booking_id)
        if not booking or booking.customer_id != customer_id:
            return False, "Booking not found."
        if booking.status != STATUS_COMPLETED or booking.rating:
            return False, "Only a completed trip can be rated, and only once."
        if stars not in range(1, 6):
            return False, "Rating must be 1 to 5."
        self._update("ride_bookings", "booking_id", booking_id, rating=stars)
        return True, "Thank you for rating your driver."

    # ---------- dispatch ----------
    def assignment_problem(self, booking, driver):
        """Return why this driver cannot take this booking, or None if they can."""
        if booking.status not in (STATUS_PENDING, STATUS_CONFIRMED):
            return f"A {booking.status.lower()} booking cannot be assigned."
        if not isinstance(driver, Driver):
            return "Driver not found."
        if driver.status != ACCOUNT_ACTIVE:
            return f"Driver account is {driver.status.lower()}."
        if not driver.on_duty:
            return f"{driver.name} is off duty."
        if driver.vehicle_type != booking.vehicle_type:
            return f"This booking needs a {booking.vehicle_type} vehicle."
        start, end = trip_window(booking)
        for other in self.bookings(driver_id=driver.user_id):
            if other.booking_id == booking.booking_id or other.status not in (
                    STATUS_CONFIRMED, STATUS_PROGRESS):
                continue
            other_start, other_end = trip_window(other)
            if start < other_end and other_start < end:
                return (f"Overlap conflict! {driver.name} already has trip {other.booking_id} "
                        f"at {other.date} {other.time}.")

    def available_drivers(self, booking_id):
        booking = self.booking(booking_id)
        return [d for d in self.users(ROLE_DRIVER)
                if booking and not self.assignment_problem(booking, d)]

    def assign_driver(self, booking_id, driver_id):
        booking = self.booking(booking_id)
        if not booking:
            return False, "Booking ID not found."
        problem = self.assignment_problem(booking, self.user(driver_id))
        if problem:
            return False, problem
        self._update("ride_bookings", "booking_id", booking_id,
                     driver_id=driver_id, status=STATUS_CONFIRMED)
        return True, f"Driver {driver_id} assigned to {booking_id}."

    def auto_assign(self):
        """Give each pending booking to the free driver with the fewest trips."""
        count = 0
        for booking in self.bookings():
            if booking.status != STATUS_PENDING or trip_window(booking)[0] < self.clock():
                continue
            free = self.available_drivers(booking.booking_id)
            if free:
                best = min(free, key=lambda d: len(self.bookings(driver_id=d.user_id)))
                count += self.assign_driver(booking.booking_id, best.user_id)[0]
        return True, f"{count} booking(s) assigned automatically."

    def unassign_driver(self, booking_id):
        booking = self.booking(booking_id)
        if not booking or booking.status != STATUS_CONFIRMED:
            return False, "Only a confirmed booking can be unassigned."
        self._update("ride_bookings", "booking_id", booking_id,
                     driver_id=UNASSIGNED, status=STATUS_PENDING)
        return True, f"Driver removed from {booking_id}."

    def advance_trip(self, booking_id, driver_id):
        """Driver moves a trip from Confirmed to In Progress to Completed."""
        booking = self.booking(booking_id)
        if not booking or booking.driver_id != driver_id:
            return False, "Trip not found."
        if booking.status == STATUS_CONFIRMED:
            if any(b.status == STATUS_PROGRESS for b in self.bookings(driver_id=driver_id)):
                return False, "Finish your current trip first."
            new_status = STATUS_PROGRESS
        elif booking.status == STATUS_PROGRESS:
            new_status = STATUS_COMPLETED
        else:
            return False, f"This trip is already {booking.status.lower()}."
        self._update("ride_bookings", "booking_id", booking_id, status=new_status)
        return True, f"Trip {booking_id} is now {new_status}."

    # ---------- reports ----------
    def receipt(self, booking_id):
        b = self.booking(booking_id)
        driver = self.user(b.driver_id)
        lines = ["MAKEIT TAXI - TRIP RECEIPT" if b.status == STATUS_COMPLETED
                 else "MAKEIT TAXI - BOOKING SUMMARY", "-" * 36,
                 f"Booking    : {b.booking_id} ({b.status})",
                 f"Passenger  : {self.user(b.customer_id).name}",
                 f"Date/Time  : {b.date} {b.time}",
                 f"From       : {b.pickup}", f"To         : {b.dropoff}",
                 f"Vehicle    : {b.vehicle_type}, {b.passengers} passenger(s)",
                 f"Driver     : {f'{driver.name} ({driver.plate_no})' if driver else UNASSIGNED}",
                 f"Distance   : {b.distance_km} km (estimate)",
                 f"Fare       : Rs {b.fare} by {b.payment}"]
        return "\n".join(lines)

    def export_csv(self, path):
        names = [f.name for f in fields(Booking)]
        with open(path, "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(names)
            for b in self.bookings():
                values = [getattr(b, n) for n in names]
                # stop spreadsheet programs running typed text as a formula
                writer.writerow([f"'{v}" if str(v).startswith(("=", "+", "-", "@")) else v
                                 for v in values])
        return True, f"Exported to {path}"