import frappe
from frappe.tests import IntegrationTestCase

from pranele_travel.pranele_travel.doctype.travel_agency.test_travel_agency import make_lead
from pranele_travel.roles import AGENCY_OWNER, AGENCY_STAFF


def make_user(email):
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			doctype="User", email=email, first_name=email.split("@")[0], send_welcome_email=0
		).insert(ignore_permissions=True)
	return email


def roles(user):
	return set(frappe.get_roles(user))


class TestAgencyRoles(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.owner = make_user("owner.r@example.com")
		self.staff = make_user("staff.r@example.com")
		if frappe.db.exists("Travel Agency", "Roles Agency"):
			frappe.delete_doc("Travel Agency", "Roles Agency", force=True)
		self.agency = frappe.get_doc(
			doctype="Travel Agency",
			agency_name="Roles Agency",
			users=[{"user": self.owner, "role": "Owner"}, {"user": self.staff, "role": "Staff"}],
		).insert()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_roles_given(self):
		self.assertTrue({AGENCY_OWNER, "Sales Manager", "Sales User"} <= roles(self.owner))
		self.assertIn(AGENCY_STAFF, roles(self.staff))
		self.assertIn("Sales User", roles(self.staff))
		self.assertNotIn("Sales Manager", roles(self.staff))
		self.assertNotIn(AGENCY_OWNER, roles(self.staff))
		# both can chat with the travel agent in Flow
		self.assertIn("Flow User", roles(self.owner))
		self.assertIn("Flow User", roles(self.staff))

	def test_change_and_remove(self):
		agency = frappe.get_doc("Travel Agency", self.agency.name)
		agency.users[1].role = "Owner"
		agency.save()
		self.assertIn(AGENCY_OWNER, roles(self.staff))
		self.assertNotIn(AGENCY_STAFF, roles(self.staff))

		agency.users = [agency.users[0]]
		agency.save()
		self.assertFalse({AGENCY_OWNER, AGENCY_STAFF, "Sales Manager", "Flow User"} & roles(self.staff))

	def test_owner_sees_all_agency_leads_staff_only_their_own(self):
		frappe.set_user(self.owner)
		owners_lead = make_lead("Asha").name
		frappe.set_user(self.staff)
		staff_lead = make_lead("Bala").name

		frappe.set_user(self.owner)
		self.assertTrue({owners_lead, staff_lead} <= set(frappe.get_list("CRM Lead", pluck="name", limit=0)))
		frappe.set_user(self.staff)
		visible = frappe.get_list("CRM Lead", pluck="name", limit=0)
		self.assertIn(staff_lead, visible)
		self.assertNotIn(owners_lead, visible)

	def test_only_owner_sees_the_people_list(self):
		frappe.set_user(self.owner)
		self.assertTrue(frappe.get_doc("Travel Agency", self.agency.name).has_permlevel_access_to("users"))
		frappe.set_user(self.staff)
		self.assertFalse(frappe.get_doc("Travel Agency", self.agency.name).has_permlevel_access_to("users"))

	def test_owner_edits_agency_details_but_not_people(self):
		frappe.set_user(self.owner)
		agency = frappe.get_doc("Travel Agency", self.agency.name)
		agency.phone = "+91 98450 00000"
		agency.save()
		self.assertFalse(agency.has_permlevel_access_to("users", permission_type="write"))

		frappe.set_user(self.staff)
		agency = frappe.get_doc("Travel Agency", self.agency.name)
		agency.phone = "+91 98450 11111"
		with self.assertRaises(frappe.PermissionError):
			agency.save()

	def test_patch_fixes_existing_members(self):
		from pranele_travel.patches.sync_agency_roles import execute

		# A member from before roles existed: no role in the list, Sales Manager by hand.
		frappe.db.set_value("Agency User", self.agency.users[1].name, "role", None)
		user = frappe.get_doc("User", self.staff)
		user.roles = [r for r in user.roles if r.role != AGENCY_STAFF]
		user.append("roles", {"role": "Sales Manager"})
		user.save()

		execute()
		self.assertEqual(frappe.db.get_value("Agency User", self.agency.users[1].name, "role"), "Staff")
		self.assertIn(AGENCY_STAFF, roles(self.staff))
		self.assertNotIn("Sales Manager", roles(self.staff))
		self.assertIn(AGENCY_OWNER, roles(self.owner))
