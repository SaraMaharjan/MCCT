# MakeIt Taxi Booking System

- Graphical app: `python gui.py`
- Text menu:     `python menu.py`
- Tests:         `python -m unittest -v`

Data is saved in `taxi_booking.db`, created on first run.

Passengers and new drivers sign up in the app. New drivers need admin approval.
These default accounts are for demonstration only.

Fares and distances are estimates from approximate coordinates. Payments are recorded, not processed.

## Files
- models.py: data classes and constants
- database.py: storage and business rules
- theme.py: colours and widgets
- gui.py, customer_ui.py, driver_ui.py, admin_ui.py: screens
- menu.py: text interface
- test_system.py: automated tests
