# Copyright (c) 2026, Navaneeth B and contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase

from pranele_travel.agency import get_user_agency


def make_user(email):
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			doctype="User", email=email, first_name=email.split("@")[0], send_welcome_email=0
		).insert(ignore_permissions=True)
	user = frappe.get_doc("User", email)
	# Sales Managers see every lead in Frappe CRM, so they show the agency wall best.
	user.add_roles("Sales User", "Sales Manager")
	return email


def make_agency(name, users):
	if frappe.db.exists("Travel Agency", name):
		frappe.delete_doc("Travel Agency", name, force=True)
	return frappe.get_doc(
		doctype="Travel Agency", agency_name=name, users=[{"user": u} for u in users]
	).insert()


def make_lead(first_name, **kwargs):
	kwargs.setdefault("lead_owner", frappe.session.user)
	return frappe.get_doc(doctype="CRM Lead", first_name=first_name, **kwargs).insert()


class TestTravelAgency(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.user_a = make_user("staff.a@example.com")
		self.user_b = make_user("staff.b@example.com")
		self.agency_a = make_agency("Test Agency A", [self.user_a]).name
		self.agency_b = make_agency("Test Agency B", [self.user_b]).name

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_staff_get_their_agency(self):
		self.assertEqual(get_user_agency(self.user_a), self.agency_a)
		self.assertEqual(get_user_agency(self.user_b), self.agency_b)
		self.assertIsNone(get_user_agency("Administrator"))

	def test_new_lead_is_stamped_with_staff_agency(self):
		frappe.set_user(self.user_a)
		lead = make_lead("Asha")
		self.assertEqual(lead.agency, self.agency_a)

	def test_staff_see_only_their_agency(self):
		frappe.set_user(self.user_a)
		lead_a = make_lead("Asha").name
		frappe.set_user(self.user_b)
		lead_b = make_lead("Bala").name
		frappe.set_user("Administrator")
		no_agency = make_lead("Nobody").name

		frappe.set_user(self.user_a)
		visible = frappe.get_list("CRM Lead", pluck="name", limit=0)
		self.assertIn(lead_a, visible)
		self.assertNotIn(lead_b, visible)
		self.assertNotIn(no_agency, visible)
		self.assertFalse(frappe.has_permission("CRM Lead", "read", lead_b))

		frappe.set_user(self.user_b)
		visible = frappe.get_list("CRM Lead", pluck="name", limit=0)
		self.assertIn(lead_b, visible)
		self.assertNotIn(lead_a, visible)

		frappe.set_user("Administrator")
		visible = frappe.get_list("CRM Lead", pluck="name", limit=0)
		self.assertTrue({lead_a, lead_b, no_agency} <= set(visible))

	def test_staff_cannot_file_a_record_under_another_agency(self):
		frappe.set_user(self.user_a)
		with self.assertRaises(frappe.PermissionError):
			make_lead("Sneaky", agency=self.agency_b)

	def test_deal_task_and_note_keep_the_lead_agency(self):
		frappe.set_user(self.user_a)
		lead = make_lead("Asha", email="asha.test@example.com")
		from crm.fcrm.doctype.crm_lead.crm_lead import convert_to_deal

		deal = convert_to_deal(lead.name)
		self.assertEqual(frappe.db.get_value("CRM Deal", deal, "agency"), self.agency_a)
		contact = frappe.db.get_value("CRM Deal", deal, "contact") or frappe.db.get_value(
			"CRM Contacts", {"parent": deal}, "contact"
		)
		self.assertEqual(frappe.db.get_value("Contact", contact, "agency"), self.agency_a)

		frappe.set_user("Administrator")
		task = frappe.get_doc(
			doctype="CRM Task", title="Call back", reference_doctype="CRM Deal", reference_docname=deal
		).insert()
		self.assertEqual(task.agency, self.agency_a)
		note = frappe.get_doc(
			doctype="FCRM Note", title="Likes hills", reference_doctype="CRM Deal", reference_docname=deal
		).insert()
		self.assertEqual(note.agency, self.agency_a)

	def test_no_sharing_or_assigning_to_another_agency(self):
		# #79: a share or an assignment used to open the record to the other agency
		from frappe.desk.form.assign_to import add as assign
		from frappe.share import add as share

		colleague = make_user("staff.a2@example.com")
		frappe.set_user(self.user_a)
		lead = make_lead("Asha").name
		with self.assertRaises(frappe.ValidationError):
			share("CRM Lead", lead, self.user_b, read=1)
		with self.assertRaises(frappe.ValidationError):
			assign({"doctype": "CRM Lead", "name": lead, "assign_to": [self.user_b]})
		# a colleague can still be given it
		frappe.set_user("Administrator")
		agency = frappe.get_doc("Travel Agency", self.agency_a)
		agency.append("users", {"user": colleague})
		agency.save()
		frappe.set_user(self.user_a)
		assign({"doctype": "CRM Lead", "name": lead, "assign_to": [colleague]})

		# an old share with another agency is removed by the patch
		frappe.set_user("Administrator")
		frappe.get_doc(
			doctype="DocShare", share_doctype="CRM Lead", share_name=lead, user=self.user_b, read=1
		).db_insert()
		from pranele_travel.patches.remove_cross_agency_shares import execute

		execute()
		frappe.set_user(self.user_b)
		self.assertFalse(frappe.has_permission("CRM Lead", "read", lead))

	def test_removing_a_person_takes_away_access(self):
		agency = frappe.get_doc("Travel Agency", self.agency_a)
		agency.users = []
		agency.save()
		self.assertIsNone(get_user_agency(self.user_a))

	def test_a_person_works_for_one_agency_only(self):
		agency = frappe.get_doc("Travel Agency", self.agency_b)
		agency.append("users", {"user": self.user_a})
		with self.assertRaises(frappe.ValidationError):
			agency.save()

	def test_user_menus_list_only_colleagues(self):
		from pranele_travel.agency import get_users

		frappe.set_user(self.user_a)
		users, crm_users = get_users()
		names = {u.name for u in crm_users}
		self.assertIn(self.user_a, names)
		self.assertNotIn(self.user_b, names)
		self.assertNotIn(self.user_b, {u.name for u in users})

		frappe.set_user("Administrator")
		_, crm_users = get_users()
		self.assertTrue({self.user_a, self.user_b} <= {u.name for u in crm_users})

	def test_lead_cannot_be_given_to_another_agency(self):
		frappe.set_user(self.user_a)
		lead = make_lead("Asha")
		lead.lead_owner = self.user_b
		with self.assertRaises(frappe.ValidationError):
			lead.save()

	def test_person_with_no_agency_sees_nothing(self):
		frappe.set_user(self.user_a)
		lead_a = make_lead("Asha").name
		frappe.set_user("Administrator")
		loner = make_user("no.agency@example.com")

		frappe.set_user(loner)
		self.assertEqual(frappe.get_list("CRM Lead", pluck="name", limit=0), [])
		self.assertFalse(frappe.has_permission("Travel Agency", "read", self.agency_a))
		self.assertFalse(frappe.has_permission("CRM Lead", "read", lead_a))

		from pranele_travel.agency import get_users

		_, crm_users = get_users()
		self.assertEqual({u.name for u in crm_users}, {loner})
