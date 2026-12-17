import frappe
from frappe.tests import IntegrationTestCase

from pranele_travel.overrides.travel_lists import TRAVEL_LIST_DOCTYPES, list_columns


class TestTravelLists(IntegrationTestCase):
	def test_every_travel_page_has_default_columns(self):
		for doctype in TRAVEL_LIST_DOCTYPES:
			controller = frappe.get_doc({"doctype": doctype}).__class__
			data = controller.default_list_data()
			keys = [column["key"] for column in data["columns"]]
			self.assertEqual(keys[-1], "modified", doctype)
			self.assertIn("name", data["rows"], doctype)
			self.assertTrue(set(keys) <= set(data["rows"]), doctype)

	def test_title_comes_first_then_list_view_fields(self):
		keys = [column["key"] for column in list_columns("Travel Supplier")["columns"]]
		self.assertEqual(keys[0], "supplier_name")
		self.assertEqual(keys.count("supplier_name"), 1)
		self.assertIn("supplier_type", keys)

	def test_doctype_without_title_shows_its_id(self):
		keys = [column["key"] for column in list_columns("Price Request")["columns"]]
		self.assertEqual(keys[0], "name")

	def test_crm_list_api_reads_travel_doctypes(self):
		from crm.api.doc import get_data

		data = get_data("Travel Quote", {}, "modified desc", view={"view_type": "list"})
		keys = [column["key"] for column in data["columns"]]
		self.assertIn("title", keys)
		self.assertIn("status", keys)
