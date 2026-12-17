import json

import frappe
from frappe.tests import IntegrationTestCase

from pranele_travel.enquiry import TRIP_FIELDS
from pranele_travel.setup.enquiry import SECTION_NAME, SOURCES, setup_enquiry


def make_lead(**kwargs):
	kwargs.setdefault("first_name", "Asha")
	return frappe.get_doc(doctype="CRM Lead", **kwargs).insert(ignore_permissions=True)


class TestEnquiryFields(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		setup_enquiry()

	def tearDown(self):
		frappe.db.rollback()

	def test_fields_exist(self):
		for dt in ("CRM Lead", "CRM Deal"):
			meta = frappe.get_meta(dt)
			for field in TRIP_FIELDS:
				self.assertTrue(meta.has_field(field), f"{dt}.{field}")

	def test_sources_exist(self):
		for source in SOURCES:
			self.assertTrue(frappe.db.exists("CRM Lead Source", source))

	def test_lead_keeps_trip_details(self):
		lead = make_lead(
			destination="Coorg",
			travel_from="2027-01-10",
			travel_to="2027-01-13",
			adults=2,
			children=2,
			budget=60000,
			source="WhatsApp",
		)
		lead.reload()
		self.assertEqual(lead.destination, "Coorg")
		self.assertEqual((lead.adults, lead.children), (2, 2))

	def test_filter_by_source(self):
		names = {source: make_lead(source=source).name for source in SOURCES}
		for source, name in names.items():
			found = frappe.get_list("CRM Lead", filters={"source": source}, pluck="name", limit=0)
			self.assertIn(name, found)
			for other_source, other in names.items():
				if other_source != source:
					self.assertNotIn(other, found)

	def test_dates_in_order(self):
		with self.assertRaises(frappe.ValidationError):
			make_lead(travel_from="2027-01-13", travel_to="2027-01-10")

	def test_no_negative_numbers(self):
		with self.assertRaises(frappe.ValidationError):
			make_lead(children=-1)

	def test_numbers_sent_as_text(self):
		# The CRM's create dialog sends numbers as strings (#80)
		lead = make_lead(adults="2", children="1", budget="45000")
		lead.reload()
		self.assertEqual((lead.adults, lead.children), (2, 1))
		with self.assertRaises(frappe.ValidationError):
			make_lead(children="-1")

	def test_at_least_one_adult(self):
		# #93
		with self.assertRaises(frappe.ValidationError):
			make_lead(adults=0)
		with self.assertRaises(frappe.ValidationError):
			make_lead(adults="0")

	def test_details_carry_over_to_deal(self):
		from crm.fcrm.doctype.crm_lead.crm_lead import convert_to_deal

		lead = make_lead(
			email="coorg.family@example.com",
			destination="Coorg",
			travel_from="2027-01-10",
			travel_to="2027-01-13",
			adults=2,
			children=1,
			budget=45000,
			source="Phone",
		)
		deal = frappe.get_doc("CRM Deal", convert_to_deal(lead.name))
		self.assertEqual(deal.destination, "Coorg")
		self.assertEqual(str(deal.travel_from), "2027-01-10")
		self.assertEqual((deal.adults, deal.children), (2, 1))
		self.assertEqual(deal.budget, 45000)
		self.assertEqual(deal.source, "Phone")

	def test_screens_show_trip_details_once(self):
		setup_enquiry()  # running twice must not add a second section
		for name in ("CRM Lead-Side Panel", "CRM Deal-Side Panel", "CRM Lead-Quick Entry"):
			if not frappe.db.exists("CRM Fields Layout", name):
				continue
			layout = frappe.db.get_value("CRM Fields Layout", name, "layout")
			self.assertEqual(layout.count(SECTION_NAME), 1, name)
			json.loads(layout)
