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


class TestPraneleBrandingOnCRM(IntegrationTestCase):
	def tearDown(self):
		frappe.db.rollback()

	def test_crm_tile_is_named_pranele(self):
		from frappe.apps import get_apps

		frappe.clear_cache()
		frappe.local.lang = "en"
		self.assertEqual(get_all_translations("en").get("CRM"), "Pranele CRM")
		titles = {app["name"]: app["title"] for app in get_apps()}
		self.assertEqual(titles.get("crm"), "Pranele CRM")

	def test_script_added_to_the_crm_page_only(self):
		from werkzeug.wrappers import Response

		from pranele_travel.branding_web import SCRIPT, add_crm_branding

		page = "<html><head><title>CRM</title></head><body></body></html>"
		for path, expected in (("/crm", True), ("/crm/leads/view/list", True), ("/desk", False)):
			response = Response(page, mimetype="text/html")
			add_crm_branding(response=response, request=frappe._dict(path=path))
			self.assertEqual(SCRIPT in response.get_data(as_text=True), expected, path)
		# only once, and never into JSON
		response = Response(page, mimetype="text/html")
		for _i in range(2):
			add_crm_branding(response=response, request=frappe._dict(path="/crm"))
		self.assertEqual(response.get_data(as_text=True).count(SCRIPT), 1)
		response = Response('{"a": "</head>"}', mimetype="application/json")
		add_crm_branding(response=response, request=frappe._dict(path="/crm/x"))
		self.assertNotIn(SCRIPT, response.get_data(as_text=True))

	def test_whatsapp_then_phone_open_the_source_list(self):
		from frappe.desk.search import search_link

		from pranele_travel.setup.enquiry import setup_enquiry

		setup_enquiry()
		results = [r["value"] for r in search_link("CRM Lead Source", "")]
		self.assertEqual(results[:2], ["WhatsApp", "Phone"])
		self.assertEqual(results[2:], sorted(results[2:]))
		# typing still filters
		self.assertEqual([r["value"] for r in search_link("CRM Lead Source", "pho")], ["Phone"])
