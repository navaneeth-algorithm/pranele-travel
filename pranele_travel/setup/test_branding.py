import frappe
from frappe.tests import IntegrationTestCase
from frappe.translate import get_all_translations

from pranele_travel.setup.branding import BRAND_LOGO, BRAND_NAME, setup_branding

EXPECTED_WORDS = {
	"Leads": "Enquiries",
	"Lead": "Enquiry",
	"Create Lead": "Create Enquiry",
	"Deals": "Trip Requests",
	"Convert to Deal": "Convert to Trip Request",
	"Lead Name": "Traveller Name",
	"Lead Owner": "Enquiry Owner",
}


class TestTravelWording(IntegrationTestCase):
	def tearDown(self):
		frappe.db.rollback()

	def test_travel_words_replace_crm_words(self):
		frappe.clear_cache()
		translations = get_all_translations("en")
		for crm_word, travel_word in EXPECTED_WORDS.items():
			self.assertEqual(translations.get(crm_word), travel_word, crm_word)

	def test_words_reach_the_crm_screens(self):
		# The CRM page loads its words with get_messages_for_boot (crm/www/crm.py).
		from frappe.translate import get_messages_for_boot

		frappe.clear_cache()
		frappe.local.lang = "en"
		self.assertEqual(get_messages_for_boot().get("Leads"), "Enquiries")

	def test_brand_filled_when_empty(self):
		frappe.db.set_single_value("FCRM Settings", {"brand_name": "", "brand_logo": ""})
		setup_branding()
		self.assertEqual(frappe.db.get_single_value("FCRM Settings", "brand_name"), BRAND_NAME)
		self.assertEqual(frappe.db.get_single_value("FCRM Settings", "brand_logo"), BRAND_LOGO)

	def test_admin_brand_is_kept(self):
		frappe.db.set_single_value("FCRM Settings", "brand_name", "Coorg Holidays")
		setup_branding()
		self.assertEqual(frappe.db.get_single_value("FCRM Settings", "brand_name"), "Coorg Holidays")
