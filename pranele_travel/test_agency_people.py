import frappe
from frappe.tests import IntegrationTestCase

from pranele_travel.agency import get_user_agency
from pranele_travel.agency_people import add_person, change_role, remove_person
from pranele_travel.roles import setup_roles
from pranele_travel.test_roles import make_user


def make_agency(name, users):
	if frappe.db.exists("Travel Agency", name):
		frappe.delete_doc("Travel Agency", name, force=True)
	return frappe.get_doc(
		doctype="Travel Agency", agency_name=name, users=[{"user": u, "role": r} for u, r in users]
	).insert(ignore_permissions=True).name


class TestAgencyPeople(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		setup_roles()
		self.owner = make_user("people.owner@example.com")
		self.other = make_user("people.other@example.com")
		self.agency = make_agency("People Agency A", users=[(self.owner, "Owner")])
		self.agency_b = make_agency("People Agency B", users=[(self.other, "Owner")])
		frappe.set_user(self.owner)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def people(self, agency=None):
		return {r.user: r.role for r in frappe.get_doc("Travel Agency", agency or self.agency).users}

	def test_owner_adds_new_staff(self):
		r = add_person("new.staff@example.com", "Nisha Staff")
		self.assertTrue(r["new_login"])
		self.assertEqual(self.people()["new.staff@example.com"], "Staff")
		self.assertEqual(get_user_agency("new.staff@example.com"), self.agency)
		roles = frappe.get_roles("new.staff@example.com")
		self.assertIn("Agency Staff", roles)
		self.assertNotIn("Agency Owner", roles)

	def test_change_role_and_remove(self):
		add_person("move.staff@example.com", "Mo Staff")
		change_role("move.staff@example.com", "Owner")
		self.assertEqual(self.people()["move.staff@example.com"], "Owner")
		self.assertIn("Agency Owner", frappe.get_roles("move.staff@example.com"))
		remove_person("move.staff@example.com")
		self.assertNotIn("move.staff@example.com", self.people())
		self.assertFalse(frappe.db.get_value("User", "move.staff@example.com", "enabled"))
		self.assertIsNone(get_user_agency("move.staff@example.com"))

	def test_agency_keeps_an_owner(self):
		with self.assertRaises(frappe.ValidationError):
			change_role(self.owner, "Staff")
		with self.assertRaises(frappe.ValidationError):
			remove_person(self.owner)

	def test_cannot_take_someone_from_another_agency(self):
		with self.assertRaises(frappe.ValidationError) as e:
			add_person(self.other, "Other Owner")
		self.assertNotIn("People Agency B", str(e.exception))

	def test_only_own_agency(self):
		with self.assertRaises(frappe.PermissionError):
			add_person("x.staff@example.com", "X", agency=self.agency_b)
		with self.assertRaises(frappe.PermissionError):
			remove_person(self.other, agency=self.agency_b)

	def test_staff_cannot_manage(self):
		add_person("plain.staff@example.com", "Plain Staff")
		frappe.set_user("plain.staff@example.com")
		with self.assertRaises(frappe.PermissionError):
			add_person("y.staff@example.com", "Y")
