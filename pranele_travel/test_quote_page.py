import frappe
from frappe.tests import IntegrationTestCase

from pranele_travel.quote_page import QUOTE_JS, QUOTE_SCRIPT, setup_quote_page


class TestQuotePage(IntegrationTestCase):
	def test_quote_page_buttons_are_a_crm_page_controller(self):
		setup_quote_page()
		script = frappe.get_doc("CRM Form Script", QUOTE_SCRIPT)
		self.assertEqual((script.dt, script.view, script.enabled), ("Travel Quote", "Form", 1))
		self.assertIn("class TravelQuote", script.script)
		self.assertNotIn("/desk/", script.script)

	def test_setup_brings_back_a_changed_or_disabled_script(self):
		setup_quote_page()
		frappe.db.set_value("CRM Form Script", QUOTE_SCRIPT, {"script": "class TravelQuote {}", "enabled": 0})
		setup_quote_page()
		script = frappe.get_doc("CRM Form Script", QUOTE_SCRIPT)
		self.assertEqual((script.script, script.enabled), (QUOTE_JS, 1))
