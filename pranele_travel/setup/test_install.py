import frappe
from frappe.tests import IntegrationTestCase

from pranele_travel.setup.install import set_crm_currency


class TestCrmCurrency(IntegrationTestCase):
	def tearDown(self):
		frappe.db.rollback()

	def test_empty_currency_becomes_inr_and_a_chosen_one_stays(self):
		frappe.db.set_single_value("FCRM Settings", "currency", None)
		set_crm_currency()
		self.assertEqual(frappe.db.get_single_value("FCRM Settings", "currency"), "INR")
		frappe.db.set_single_value("FCRM Settings", "currency", "EUR")
		set_crm_currency()
		self.assertEqual(frappe.db.get_single_value("FCRM Settings", "currency"), "EUR")
