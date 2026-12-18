"""Automated tests. Run: python -m unittest -v"""

import os
import tempfile
import unittest
from datetime import datetime

from database import TaxiSystemManager
from models import *


class TaxiTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.folder.name, "test.db")
        self.db = self.open_db()
        self.db.register_customer("asha", "secret1", "Asha Rai", "Patan",
                                  "9812345678", "asha@example.com")
        self.rider = self.db.authenticate("asha", "secret1", ROLE_CUSTOMER)

    def tearDown(self):
        self.db.close()
        self.folder.cleanup()

    def open_db(self):
        return TaxiSystemManager(self.path, clock=lambda: datetime(2026, 12, 1, 9, 0))

    def book(self, time="10:00", vehicle="Standard", date="2026-12-20"):
        return self.db.create_booking(self.rider.user_id, "Thamel", "Patan", date, time, vehicle)

    def driver(self, username):
        return self.db.authenticate(username, "pass123", ROLE_DRIVER)

    def test_all_roles_can_log_in(self):
        self.assertIsNotNone(self.rider)
        self.assertIsNotNone(self.driver("driver1"))
        self.assertIsNotNone(self.db.authenticate("admin", "admin123", ROLE_ADMIN))
        self.assertIsNone(self.db.authenticate("asha", "wrong", ROLE_CUSTOMER))

    def test_registration_validation(self):
        ok, message = self.db.register_customer("asha", "secret1", "A", "B",
                                                "9812345678", "a@b.co")
        self.assertFalse(ok)
        self.assertEqual(message, "Username already exists.")
        self.assertFalse(self.db.register_customer("new", "secret1", "A", "B",
                                                   "abc", "a@b.co")[0])

    def test_driver_needs_approval(self):
        self.assertTrue(self.db.register_driver("ravi", "secret1", "Ravi", "9800000009",
                                                "r@x.com", "LIC-5", "Standard", "BA 1")[0])
        ravi = self.db.authenticate("ravi", "secret1", ROLE_DRIVER)
        self.book()
        self.assertFalse(self.db.assign_driver("B101", ravi.user_id)[0])
        self.db.set_account_status(ravi.user_id, ACCOUNT_ACTIVE)
        self.assertTrue(self.db.assign_driver("B101", ravi.user_id)[0])

    def test_invalid_bookings_rejected(self):
        self.assertFalse(self.book(date="2020-01-01")[0])
        self.assertFalse(self.book(time="25:00")[0])
        self.assertFalse(self.db.create_booking(self.rider.user_id, "Patan", "patan",
                                                "2026-12-20", "10:00")[0])

    def test_no_overlapping_trips(self):
        self.book("10:00")
        self.book("10:30")
        self.book("12:00")
        d1 = self.driver("driver1").user_id
        self.assertTrue(self.db.assign_driver("B101", d1)[0])
        self.assertFalse(self.db.assign_driver("B102", d1)[0])
        self.assertTrue(self.db.assign_driver("B103", d1)[0])

    def test_edit_releases_driver(self):
        self.book()
        self.db.assign_driver("B101", self.driver("driver1").user_id)
        self.db.update_booking("B101", self.rider.user_id, "Thamel", "Boudha",
                               "2026-12-21", "11:00")
        booking = self.db.booking("B101")
        self.assertEqual((booking.driver_id, booking.status), (UNASSIGNED, STATUS_PENDING))

    def test_other_customer_cannot_cancel(self):
        self.book()
        self.assertFalse(self.db.cancel_booking("B101", "C999")[0])
        self.assertTrue(self.db.cancel_booking("B101", self.rider.user_id)[0])

    def test_full_trip_earnings_and_rating(self):
        self.book(vehicle="XL")
        self.assertTrue(self.db.auto_assign()[0])
        d3 = self.driver("driver3").user_id
        self.assertEqual(self.db.booking("B101").driver_id, d3)
        self.db.advance_trip("B101", d3)
        self.db.advance_trip("B101", d3)
        self.assertEqual(self.db.booking("B101").status, STATUS_COMPLETED)
        self.assertGreater(self.db.driver_earnings(d3), 0)
        self.assertTrue(self.db.rate_booking("B101", self.rider.user_id, 5)[0])
        self.assertEqual(self.db.driver_rating(d3), 5)

    def test_data_reloads_after_restart(self):
        self.book()
        self.db.close()
        self.db = self.open_db()
        self.assertEqual(self.db.booking("B101").pickup, "Thamel")


if __name__ == "__main__":
    unittest.main()
