import frappe
from frappe.tests import IntegrationTestCase

from pranele_travel.crm_pages import PAGE_SCRIPTS, TRIP_SCRIPT, setup_crm_pages


class TestCrmPages(IntegrationTestCase):
	def test_each_page_gets_a_crm_page_controller_named_after_its_doctype(self):
		setup_crm_pages()
		for name, (doctype, _script) in PAGE_SCRIPTS.items():
			script = frappe.get_doc("CRM Form Script", name)
			self.assertEqual((script.dt, script.view, script.enabled), (doctype, "Form", 1))
			self.assertIn("class " + doctype.replace(" ", "") + " {", script.script)
			# every button stays inside the CRM
			self.assertNotIn("/desk/", script.script)
			self.assertNotIn("/app/", script.script)

	def test_setup_brings_back_a_changed_or_disabled_script(self):
		setup_crm_pages()
		frappe.db.set_value("CRM Form Script", TRIP_SCRIPT, {"script": "class Trip {}", "enabled": 0})
		setup_crm_pages()
		script = frappe.get_doc("CRM Form Script", TRIP_SCRIPT)
		self.assertEqual((script.script, script.enabled), (PAGE_SCRIPTS[TRIP_SCRIPT][1], 1))
