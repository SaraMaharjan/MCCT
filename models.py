"""Data classes and shared constants (abstraction: only essential data is kept)."""

from dataclasses import dataclass

ROLES = ROLE_CUSTOMER, ROLE_DRIVER, ROLE_ADMIN = "Customer", "Driver", "Admin"

STATUSES = (STATUS_PENDING, STATUS_CONFIRMED, STATUS_PROGRESS, STATUS_COMPLETED,
            STATUS_CANCELLED) = "Pending", "Confirmed", "In Progress", "Completed", "Cancelled"

ACCOUNT_ACTIVE, ACCOUNT_PENDING, ACCOUNT_SUSPENDED = "Active", "Awaiting Approval", "Suspended"
UNASSIGNED = "Unassigned"
PAYMENTS = ("Cash", "eSewa", "Khalti", "Card")  # recorded only, no real payment is taken

# Vehicle class: (base fare in Rs, price per km in Rs, seats)
VEHICLES = {"Standard": (100, 45, 4), "Premium": (180, 70, 4), "XL": (220, 80, 7)}

# Known places (latitude, longitude, approximate), used for distance, fare and map
PLACES = {
    "Airport (TIA)": (27.6981, 85.3592), "Balaju": (27.7343, 85.3042),
    "Baneshwor": (27.6915, 85.3420), "Bhaktapur": (27.6710, 85.4298),
    "Boudha": (27.7215, 85.3620), "Chabahil": (27.7172, 85.3466),
    "Kalanki": (27.6933, 85.2815), "Koteshwor": (27.6756, 85.3459),
    "Lagankhel": (27.6667, 85.3225), "Maharajgunj": (27.7397, 85.3300),
    "New Road": (27.7040, 85.3110), "Patan": (27.6727, 85.3250),
    "Swayambhu": (27.7149, 85.2904), "Thamel": (27.7154, 85.3123),
}


@dataclass
class User:
    user_id: str
    username: str
    name: str
    phone: str = ""
    email: str = ""
    status: str = ACCOUNT_ACTIVE


@dataclass
class Customer(User):
    address: str = ""


@dataclass
class Driver(User):
    license_no: str = ""
    vehicle_type: str = "Standard"
    plate_no: str = ""
    on_duty: int = 1


class Admin(User):
    pass


@dataclass
class Booking:
    booking_id: str
    customer_id: str
    pickup: str
    dropoff: str
    date: str  # YYYY-MM-DD
    time: str  # HH:MM (24-hour)
    vehicle_type: str = "Standard"
    passengers: int = 1
    payment: str = "Cash"
    notes: str = ""
    distance_km: float = 0.0
    fare: int = 0
    driver_id: str = UNASSIGNED
    status: str = STATUS_PENDING
    rating: int = 0
