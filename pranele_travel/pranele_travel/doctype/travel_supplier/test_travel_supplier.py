# Copyright (c) 2026, Navaneeth B and contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase

from pranele_travel.pranele_travel.doctype.travel_supplier.travel_supplier import search_suppliers
from pranele_travel.test_roles import make_user


def make_agency(name, owner, staff):
	if frappe.db.exists("Travel Agency", name):
		frappe.delete_doc("Travel Agency", name, force=True)
	return frappe.get_doc(
		doctype="Travel Agency",
		agency_name=name,
		users=[{"user": owner, "role": "Owner"}, {"user": staff, "role": "Staff"}],
	).insert()


def make_supplier(name, supplier_type, city, **kwargs):
	return frappe.get_doc(
		doctype="Travel Supplier", supplier_name=name, supplier_type=supplier_type, city=city, **kwargs
	).insert()


class TestTravelSupplier(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.owner_a = make_user("owner.sa@example.com")
		self.staff_a = make_user("staff.sa@example.com")
		self.owner_b = make_user("owner.sb@example.com")
		self.staff_b = make_user("staff.sb@example.com")
		self.agency_a = make_agency("Supplier Agency A", self.owner_a, self.staff_a).name
		self.agency_b = make_agency("Supplier Agency B", self.owner_b, self.staff_b).name

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_search_by_place_and_type(self):
		frappe.set_user(self.staff_a)
		taxi = make_supplier("Ravi Cabs", "Taxi", "Madikeri", phone="+91 90000 00001").name
		hotel = make_supplier("Coorg Hills Resort", "Hotel", "Virajpet").name

		self.assertEqual([s.name for s in search_suppliers("Taxi", "Madikeri")], [taxi])
		self.assertEqual([s.name for s in search_suppliers(city="Viraj")], [hotel])
		self.assertEqual({s.name for s in search_suppliers()}, {taxi, hotel})

	def test_inactive_hidden_but_kept(self):
		frappe.set_user(self.staff_a)
		taxi = make_supplier("Ravi Cabs", "Taxi", "Madikeri")
		taxi.active = 0
		taxi.save()
		self.assertEqual(search_suppliers("Taxi"), [])
		self.assertEqual([s.name for s in search_suppliers("Taxi", include_inactive=True)], [taxi.name])
		self.assertTrue(frappe.db.exists("Travel Supplier", taxi.name))

	def test_each_agency_sees_its_own_suppliers(self):
		frappe.set_user(self.staff_a)
		mine = make_supplier("Ravi Cabs", "Taxi", "Madikeri")
		self.assertEqual(mine.agency, self.agency_a)
		frappe.set_user(self.staff_b)
		theirs = make_supplier("Ravi Cabs", "Taxi", "Madikeri").name  # same name, other agency: fine
		self.assertEqual([s.name for s in search_suppliers()], [theirs])
		self.assertFalse(frappe.has_permission("Travel Supplier", "read", mine.name))

	def test_no_duplicate_in_same_place(self):
		frappe.set_user(self.staff_a)
		make_supplier("Ravi Cabs", "Taxi", "Madikeri")
		with self.assertRaises(frappe.ValidationError):
			make_supplier("Ravi Cabs", "Taxi", "Madikeri")

	def test_bank_details_owner_only(self):
		frappe.set_user(self.owner_a)
		name = make_supplier("Coorg Hills Resort", "Hotel", "Virajpet", bank_account_number="1234567890").name
		supplier = frappe.get_doc("Travel Supplier", name)
		self.assertEqual(supplier.bank_account_number, "1234567890")

		frappe.set_user(self.staff_a)
		supplier = frappe.get_doc("Travel Supplier", name)
		supplier.apply_fieldlevel_read_permissions()
		self.assertFalse(supplier.get("bank_account_number"))
		# staff can still edit the rest without wiping bank details
		supplier = frappe.get_doc("Travel Supplier", name)
		supplier.phone = "+91 90000 00002"
		supplier.save()
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Travel Supplier", name, "bank_account_number"), "1234567890")

	def test_staff_cannot_delete(self):
		frappe.set_user(self.staff_a)
		name = make_supplier("Ravi Cabs", "Taxi", "Madikeri").name
		with self.assertRaises(frappe.PermissionError):
			frappe.delete_doc("Travel Supplier", name)
