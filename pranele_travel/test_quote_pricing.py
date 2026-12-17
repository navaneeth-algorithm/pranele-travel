import frappe
from frappe.tests import IntegrationTestCase

from pranele_travel.quote_pricing import PRICING_JS, PRICING_SCRIPT, setup_quote_pricing


class TestQuotePricing(IntegrationTestCase):
	def test_pricing_help_is_a_crm_page_controller_for_quote_and_lines(self):
		setup_quote_pricing()
		script = frappe.get_doc("CRM Form Script", PRICING_SCRIPT)
		self.assertEqual((script.dt, script.view, script.enabled), ("Travel Quote", "Form", 1))
		# the parent class must come first: CRM ties a child class to the parent before it
		self.assertLess(script.script.index("class TravelQuote"), script.script.index("class QuoteLine"))
		self.assertIn("rate_contract.find_rate", script.script)
		self.assertIn('setFieldHtml("summary_html"', script.script)
		self.assertNotIn("/desk/", script.script)

	def test_setup_brings_back_a_changed_or_disabled_script(self):
		setup_quote_pricing()
		frappe.db.set_value(
			"CRM Form Script", PRICING_SCRIPT, {"script": "class TravelQuote {}", "enabled": 0}
		)
		setup_quote_pricing()
		script = frappe.get_doc("CRM Form Script", PRICING_SCRIPT)
		self.assertEqual((script.script, script.enabled), (PRICING_JS, 1))
