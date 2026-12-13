# Copyright (c) 2026, Navaneeth B and contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase

from pranele_travel.pranele_travel.doctype.rate_contract.rate_contract import find_rate
from pranele_travel.pranele_travel.doctype.travel_supplier.test_travel_supplier import (
	make_agency,
	make_supplier,
)
from pranele_travel.test_roles import make_user

DELUXE_CP = {"description": "Deluxe", "meal_plan": "CP (breakfast)"}


def make_contract(supplier, valid_from, valid_to, rates, blackout_dates=None):
	return frappe.get_doc(
		doctype="Rate Contract",
		supplier=supplier,
		valid_from=valid_from,
		valid_to=valid_to,
		rates=rates,
		blackout_dates=blackout_dates or [],
	).insert()


def room(rate, **kwargs):
	return {"service_type": "Room", **DELUXE_CP, "rate": rate, **kwargs}


class TestRateContract(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.owner = make_user("owner.rc@example.com")
		self.staff = make_user("staff.rc@example.com")
		self.agency = make_agency("Rates Agency", self.owner, self.staff).name
		frappe.set_user(self.staff)
		self.hotel = make_supplier("Coorg Hills Resort", "Hotel", "Virajpet").name
		self.contract = make_contract(
			self.hotel,
			"2026-10-01",
			"2027-01-31",
			[
				room(4500),
				room(6500, season="Peak", season_from="2026-12-20", season_to="2027-01-05"),
				{"service_type": "Extra bed", "rate": 1200},
			],
			[{"from_date": "2026-12-24", "to_date": "2026-12-26", "reason": "Christmas"}],
		)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_rate_found(self):
		result = find_rate(self.hotel, "Room", "2026-12-15", **DELUXE_CP)
		self.assertTrue(result["found"])
		self.assertEqual(result["rate"], 4500)
		self.assertEqual(result["rate_contract"], self.contract.name)
		self.assertEqual(find_rate(self.hotel, "Extra bed", "2026-11-02")["rate"], 1200)

	def test_season_rate_wins_in_season(self):
		result = find_rate(self.hotel, "Room", "2026-12-30", **DELUXE_CP)
		self.assertEqual((result["rate"], result["season"]), (6500, "Peak"))

	def test_blackout_refused(self):
		result = find_rate(self.hotel, "Room", "2026-12-25", **DELUXE_CP)
		self.assertFalse(result["found"])
		self.assertEqual(result["reason"], "blackout")
		self.assertIn("Christmas", result["message"])

	def test_expired_refused(self):
		result = find_rate(self.hotel, "Room", "2027-03-10", **DELUXE_CP)
		self.assertEqual((result["found"], result["reason"]), (False, "expired"))

	def test_no_rate_for_service(self):
		result = find_rate(self.hotel, "Guide per day", "2026-12-15")
		self.assertEqual(result["reason"], "no_rate")

	def test_newest_contract_wins_on_overlap(self):
		newer = make_contract(self.hotel, "2026-12-01", "2027-02-28", [room(5000)])
		result = find_rate(self.hotel, "Room", "2026-12-15", **DELUXE_CP)
		self.assertEqual((result["rate"], result["rate_contract"]), (5000, newer.name))

	def test_contract_takes_supplier_agency(self):
		self.assertEqual(self.contract.agency, self.agency)

	def test_dates_checked(self):
		with self.assertRaises(frappe.ValidationError):
			make_contract(self.hotel, "2027-02-01", "2027-01-01", [room(4000)])
		with self.assertRaises(frappe.ValidationError):
			make_contract(self.hotel, "2027-02-01", "2027-03-01", [room(4000, season_from="2027-02-10")])

	def test_other_agency_cannot_see_rates(self):
		frappe.set_user("Administrator")
		other = make_user("staff.rc2@example.com")
		make_agency("Rates Agency 2", make_user("owner.rc2@example.com"), other)
		frappe.set_user(other)
		self.assertFalse(frappe.has_permission("Rate Contract", "read", self.contract.name))
		self.assertEqual(find_rate(self.hotel, "Room", "2026-12-15", **DELUXE_CP)["reason"], "no_contract")
