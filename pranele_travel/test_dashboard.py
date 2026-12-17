import json

import frappe
from frappe.desk.doctype.number_card.number_card import get_result
from frappe.utils import add_days, getdate, nowdate

from pranele_travel.pranele_travel.doctype.travel_supplier.test_travel_supplier import make_agency
from pranele_travel.test_quotes import QuoteTestCase
from pranele_travel.test_roles import make_user

CARDS = {
	"new": "Pranele New Enquiries",
	"today": "Pranele Trips Under Way Today",
	"concerns": "Pranele Open Traveller Concerns",
	"revenue": "Pranele Revenue",
}


def card_value(card: str):
	"""What the dashboard shows: the card's filters, with today's date for the dynamic ones."""
	doc = frappe.get_doc("Number Card", card)
	filters = json.loads(doc.filters_json)
	for doctype, field, op, value in json.loads(doc.dynamic_filters_json or "[]"):
		filters.append([doctype, field, op, nowdate() if "get_today" in value else value, False])
	return get_result(doc.as_dict(), filters)


class TestDashboard(QuoteTestCase):
	def make_trip(self, start, end, price, status="Planned"):
		frappe.set_user("Administrator")
		deal = frappe.get_doc(doctype="CRM Deal", destination="Coorg", agency=self.agency).insert(
			ignore_permissions=True
		)
		trip = frappe.get_doc(
			doctype="Trip",
			deal=deal.name,
			agency=self.agency,
			destination="Coorg",
			travel_from=start,
			travel_to=end,
			selling_price=price,
			status=status,
		).insert(ignore_permissions=True)
		frappe.set_user(self.owner)
		return trip

	def setUp(self):
		super().setUp()
		today = getdate(nowdate())
		frappe.set_user("Administrator")
		for name in ("Asha", "Biju"):
			frappe.get_doc(doctype="CRM Lead", first_name=name, agency=self.agency, status="New").insert(
				ignore_permissions=True
			)
		frappe.get_doc(doctype="CRM Lead", first_name="Old", agency=self.agency, status="Contacted").insert(
			ignore_permissions=True
		)
		self.under_way = self.make_trip(add_days(today, -1), add_days(today, 1), 50000)
		self.make_trip(add_days(today, 5), add_days(today, 8), 30000)
		self.make_trip(add_days(today, -1), add_days(today, 1), 99999, status="Cancelled")
		frappe.set_user(self.staff)
		frappe.get_doc(
			doctype="Trip Issue", trip=self.under_way.name, issue="AC not working in the room"
		).insert()
		resolved = frappe.get_doc(
			doctype="Trip Issue", trip=self.under_way.name, issue="Driver late"
		).insert()
		resolved.status = "Resolved"
		resolved.resolution = "Spoke to the driver, sent another car"
		resolved.save()
		frappe.set_user(self.owner)

	def test_each_number_matches_its_list(self):
		self.assertEqual(
			card_value(CARDS["new"]), frappe.db.count("CRM Lead", {"status": "New", "agency": self.agency})
		)
		self.assertEqual(card_value(CARDS["new"]), 2)
		self.assertEqual(card_value(CARDS["today"]), 1)
		self.assertEqual(card_value(CARDS["concerns"]), 1)
		self.assertEqual(card_value(CARDS["revenue"]), 80000)

	def test_other_agency_sees_none_of_it(self):
		frappe.set_user("Administrator")
		other = make_user("owner.db2@example.com")
		make_agency("Dashboard Agency 2", other, make_user("staff.db2@example.com"))
		frappe.set_user(other)
		for card in CARDS.values():
			self.assertFalse(card_value(card), card)
		issue = frappe.get_list("Trip Issue", pluck="name")
		self.assertEqual(issue, [])

	def test_crm_dashboard_counts_own_agency_only(self):
		# #78: the CRM dashboard's queries are raw SQL, so they must add the agency themselves
		from crm.api.dashboard import get_ongoing_deals, get_total_leads

		frappe.set_user("Administrator")
		other_owner = make_user("owner.db3@example.com")
		other = make_agency("Dashboard Agency 3", other_owner, make_user("staff.db3@example.com")).name
		for name in ("Other1", "Other2", "Other3"):
			frappe.get_doc(doctype="CRM Lead", first_name=name, agency=other, status="New").insert(
				ignore_permissions=True
			)
		start, end = add_days(nowdate(), -1), nowdate()
		frappe.set_user(self.owner)
		own_leads = frappe.db.count("CRM Lead", {"agency": self.agency, "creation": (">=", start)})
		self.assertEqual(get_total_leads(start, end)["value"], own_leads)
		own_deals = frappe.db.count("CRM Deal", {"agency": self.agency})
		self.assertLessEqual(get_ongoing_deals(start, end)["value"], own_deals)
		frappe.set_user(other_owner)
		self.assertEqual(get_total_leads(start, end)["value"], 3)
		frappe.set_user("Administrator")
		self.assertGreaterEqual(get_total_leads(start, end)["value"], own_leads + 3)

	def test_concern_takes_trip_agency_and_resolving_needs_a_note(self):
		frappe.set_user(self.staff)
		issue = frappe.get_doc(doctype="Trip Issue", trip=self.under_way.name, issue="Lost luggage").insert()
		self.assertEqual(issue.agency, self.agency)
		self.assertEqual(issue.status, "Open")
		issue.status = "Resolved"
		self.assertRaises(frappe.ValidationError, issue.save)
		issue.reload()
		issue.status = "Resolved"
		issue.resolution = "Found at the airport"
		issue.save()
		self.assertTrue(issue.resolved_on)

	def test_agency_members_land_on_pranele_crm(self):
		self.assertEqual(frappe.db.get_value("User", self.staff, "default_app"), "crm")
		self.assertEqual(frappe.db.get_value("User", self.owner, "default_app"), "crm")

	def test_home_page_shows_every_number(self):
		# the page finds each number by its label, so every block must name a label
		workspace = frappe.get_doc("Workspace", "Pranele Travel")
		labels = {row.label for row in workspace.number_cards}
		blocks = [
			b["data"]["number_card_name"] for b in json.loads(workspace.content) if b["type"] == "number_card"
		]
		self.assertEqual(sorted(blocks), sorted(labels))
		self.assertEqual({row.number_card_name for row in workspace.number_cards}, set(CARDS.values()))
