import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from pranele_travel.clients import send_id_expiry_reminders, setup_clients
from pranele_travel.test_roles import make_user


def make_contact(first_name="Asha", consent_id=1, travellers=None):
	return frappe.get_doc(
		doctype="Contact",
		first_name=first_name,
		consent_messages=1,
		consent_id=consent_id,
		travellers=travellers or [],
	).insert()


def passport(name, expires_in_days, number="P1234567"):
	return {
		"traveller_name": name,
		"relation": "Self",
		"id_type": "Passport",
		"id_number": number,
		"id_expiry": add_days(today(), expires_in_days),
	}


def expiry_tasks(contact=None):
	filters = {"title": ["like", "%expires on%"]}
	if contact:
		filters.update({"reference_doctype": "Contact", "reference_docname": contact})
	return frappe.get_all("CRM Task", filters=filters, fields=["name", "title", "assigned_to", "agency"])


class TestClientProfiles(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		setup_clients()
		self.owner = make_user("owner.c@example.com")
		self.staff = make_user("staff.c@example.com")
		if frappe.db.exists("Travel Agency", "Clients Agency"):
			frappe.delete_doc("Travel Agency", "Clients Agency", force=True)
		self.agency = frappe.get_doc(
			doctype="Travel Agency",
			agency_name="Clients Agency",
			users=[{"user": self.owner, "role": "Owner"}, {"user": self.staff, "role": "Staff"}],
		).insert()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_family_with_travellers(self):
		contact = make_contact(
			travellers=[
				passport("Asha Rao", 400),
				passport("Ravi Rao", 400, "P7654321"),
				{"traveller_name": "Mira Rao", "relation": "Child"},
			]
		)
		self.assertEqual(len(contact.travellers), 3)

	def test_no_id_without_consent(self):
		with self.assertRaises(frappe.ValidationError):
			make_contact(consent_id=0, travellers=[passport("Asha Rao", 400)])
		# a traveller without ID details is fine
		make_contact(consent_id=0, travellers=[{"traveller_name": "Asha Rao"}])

	def test_only_owner_sees_id_details(self):
		frappe.set_user(self.owner)
		name = make_contact(travellers=[passport("Asha Rao", 400)]).name

		contact = frappe.get_doc("Contact", name)
		self.assertTrue(
			contact.has_permlevel_access_to(
				"id_number", df=frappe.get_meta("Traveller").get_field("id_number")
			)
		)

		frappe.set_user(self.staff)
		contact = frappe.get_doc("Contact", name)
		contact.apply_fieldlevel_read_permissions()
		self.assertEqual(contact.travellers[0].traveller_name, "Asha Rao")
		self.assertFalse(contact.travellers[0].get("id_number"))

	def test_expiry_reminder_once(self):
		frappe.db.set_single_value("Travel CRM Settings", "id_expiry_warning_days", 90)
		frappe.set_user(self.staff)
		soon = make_contact("Soon", travellers=[passport("Soon Rao", 30)]).name
		later = make_contact("Later", travellers=[passport("Later Rao", 200)]).name
		frappe.set_user("Administrator")

		send_id_expiry_reminders()
		tasks = expiry_tasks(soon)
		self.assertEqual(len(tasks), 1)
		self.assertIn("Soon Rao", tasks[0].title)
		self.assertEqual(tasks[0].assigned_to, self.staff)
		self.assertEqual(tasks[0].agency, self.agency.name)
		self.assertEqual(expiry_tasks(later), [])

		send_id_expiry_reminders()  # the next day: no second task
		self.assertEqual(len(expiry_tasks(soon)), 1)

	def test_warning_period_setting(self):
		frappe.db.set_single_value("Travel CRM Settings", "id_expiry_warning_days", 10)
		name = make_contact(travellers=[passport("Asha Rao", 30)]).name
		send_id_expiry_reminders()
		self.assertEqual(expiry_tasks(name), [])

	def test_unsaved_settings_use_90_days(self):
		frappe.db.delete("Singles", {"doctype": "Travel CRM Settings"})
		frappe.clear_cache(doctype="Travel CRM Settings")
		name = make_contact(travellers=[passport("Asha Rao", 30)]).name
		send_id_expiry_reminders()
		self.assertEqual(len(expiry_tasks(name)), 1)

	def test_travellers_button_on_crm_client_page(self):
		from pranele_travel.clients import TRAVELLERS_SCRIPT

		script = frappe.get_doc("CRM Form Script", TRAVELLERS_SCRIPT)
		self.assertEqual((script.dt, script.view, script.enabled), ("Contact", "Form", 1))
		self.assertIn("Client Travellers", script.script)
		self.assertNotIn("/desk/", script.script)
