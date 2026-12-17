import json

import frappe
from frappe.tests import IntegrationTestCase

from pranele_travel.setup import demo
from pranele_travel.setup.client_forms import (
	COMPANY_FIELDS,
	COMPANY_LABEL,
	ORGANIZATION_SECTIONS,
	simplify_layout,
)
from pranele_travel.setup.one_app import MENU_END, TRAVEL_MENU, add_travel_menu, set_home_app


def menu_rows():
	return [(row.name1, row.hidden) for row in frappe.get_single("FCRM Settings").dropdown_items]


def layout_sections(name):
	layout = json.loads(frappe.db.get_value("CRM Fields Layout", name, "layout") or "[]")
	if layout and "sections" in layout[0]:
		return [section for tab in layout for section in tab["sections"]]
	return layout


def layout_fields(name):
	return {
		field
		for section in layout_sections(name)
		for column in section.get("columns", [])
		for field in column.get("fields", [])
	}


class TestOneApp(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_one_tile_and_the_crm_opens_after_login(self):
		from frappe.apps import get_apps, get_default_path

		frappe.clear_cache()
		self.assertEqual([app["name"] for app in get_apps()], ["crm"])
		self.assertEqual(frappe.db.get_single_value("System Settings", "default_app"), "crm")
		self.assertEqual(get_default_path(), "/crm")

	def test_old_default_moves_to_the_crm_and_an_admin_choice_stays(self):
		frappe.db.set_single_value("System Settings", "default_app", "pranele_travel")
		frappe.db.set_value("User", "Administrator", "default_app", "pranele_travel")
		set_home_app()
		self.assertEqual(frappe.db.get_single_value("System Settings", "default_app"), "crm")
		self.assertEqual(frappe.db.get_value("User", "Administrator", "default_app"), "crm")
		frappe.db.set_single_value("System Settings", "default_app", "frappe")
		set_home_app()
		self.assertEqual(frappe.db.get_single_value("System Settings", "default_app"), "frappe")

	def test_travel_menu_is_at_the_top_of_the_crm_menu_once(self):
		rows = menu_rows()
		names = [name for name, _hidden in rows]
		travel = [name for name, *_rest in TRAVEL_MENU]
		self.assertEqual(names[: len(travel)], travel)
		self.assertEqual(travel[-1], MENU_END)
		# sales and pricing, then trips, then suppliers, each group closed by a line
		types = [row.type for row in frappe.get_single("FCRM Settings").dropdown_items][: len(travel)]
		self.assertEqual(types.count("Separator"), 3)
		# the CRM's own items are still there, after ours
		self.assertIn("logout", names)
		add_travel_menu()
		self.assertEqual(menu_rows(), rows)

	def test_travel_desk_leads_back_to_the_crm_first(self):
		first = frappe.get_doc("Sidebar", "Pranele Travel").items[0]
		self.assertEqual((first.label, first.url), ("Back to Pranele CRM", "/crm"))
		shortcut = frappe.get_doc("Workspace", "Pranele Travel").shortcuts[0]
		self.assertEqual((shortcut.label, shortcut.url), ("Back to Pranele CRM", "/crm"))

	def test_travel_menu_keeps_what_an_admin_hid_and_brings_back_a_lost_row(self):
		settings = frappe.get_single("FCRM Settings")
		for row in settings.dropdown_items:
			if row.name1 == "pranele_rates":
				row.hidden = 1
		settings.dropdown_items = [row for row in settings.dropdown_items if row.name1 != "pranele_trips"]
		settings.save()
		add_travel_menu()
		rows = dict(menu_rows())
		self.assertEqual(rows["pranele_rates"], 1)
		self.assertIn("pranele_trips", rows)
		names = [name for name, _hidden in menu_rows()]
		self.assertLess(names.index("pranele_trips"), names.index(MENU_END))
		self.assertEqual(names.count(MENU_END), 1)


class TestClientForms(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.db.rollback()

	def test_company_is_one_optional_field(self):
		for doctype in ("CRM Lead", "CRM Deal"):
			field = frappe.get_meta(doctype).get_field("organization")
			self.assertEqual(field.label, COMPANY_LABEL)
			self.assertFalse(field.reqd, doctype)
			for layout_type in ("Quick Entry", "Side Panel", "Data Fields"):
				name = f"{doctype}-{layout_type}"
				fields = layout_fields(name)
				self.assertFalse(fields & COMPANY_FIELDS, name)
				self.assertIn("organization", fields, name)

	def test_new_trip_request_form_asks_for_the_person_before_the_company(self):
		names = [section.get("name") for section in layout_sections("CRM Deal-Quick Entry")]
		# no switch between an existing and a new organisation
		self.assertFalse(set(names) & ORGANIZATION_SECTIONS)
		self.assertLess(names.index("contact_details_section"), names.index("company_section"))

	def test_enquiry_and_trip_request_save_without_a_company(self):
		lead = frappe.get_doc(doctype="CRM Lead", first_name="Meera", destination="Ooty").insert()
		self.assertFalse(lead.organization)
		deal = frappe.get_doc(doctype="CRM Deal", destination="Ooty", adults=2).insert()
		self.assertFalse(deal.organization)

	def test_tabbed_layout_and_fields_kept(self):
		layout = [
			{
				"name": "first_tab",
				"sections": [
					{
						"name": "details_section",
						"label": "Organization Details",
						"columns": [
							{"name": "a", "fields": ["organization", "industry", "website"]},
							{"name": "b", "fields": ["no_of_employees"]},
						],
					},
					{"name": "contacts_section", "contacts": []},
					{"name": "only_company", "columns": [{"name": "c", "fields": ["annual_revenue"]}]},
				],
			}
		]
		sections = simplify_layout(layout)[0]["sections"]
		self.assertEqual(
			sections,
			[
				{
					"name": "details_section",
					"label": "Details",
					"columns": [{"name": "a", "fields": ["organization"]}],
				},
				{"name": "contacts_section", "contacts": []},
			],
		)


class TestDemo(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		# make_demo and remove_demo commit; keep the test's records apart from any real demo
		self.addCleanup(demo.remove_demo)

	def test_make_and_remove_the_demo(self):
		if demo.demo_exists():
			demo.remove_demo()
		agency = demo.make_demo()
		self.assertEqual(agency, demo.DEMO_AGENCY)
		lead = frappe.get_doc("CRM Lead", {"agency": agency, "first_name": "Priya"})
		self.assertEqual((lead.destination, lead.adults, lead.children), ("Coorg", 2, 1))
		self.assertFalse(lead.organization)
		deal = frappe.get_doc("CRM Deal", {"agency": agency})
		self.assertEqual(deal.organization, "Nair family")
		self.assertEqual(len(frappe.get_all("Contact", filters={"company_name": "Nair family"})), 2)
		quote = frappe.get_doc("Travel Quote", {"agency": agency})
		# a price for each of the three options, from the rate contracts and the taxi offer
		for option in ("budget", "standard", "premium"):
			self.assertGreater(quote.get(f"{option}_sell"), 0, option)
		self.assertLess(quote.budget_sell, quote.standard_sell)
		self.assertLess(quote.standard_sell, quote.premium_sell)
		# once only
		self.assertRaises(frappe.ValidationError, demo.make_demo)

		self.assertGreater(demo.remove_demo(), 10)
		self.assertFalse(demo.demo_exists())
		self.assertFalse(frappe.db.exists("CRM Organization", "Nair family"))
		for doctype in ("Travel Agency", "CRM Lead", "CRM Deal", "Travel Quote", "Travel Supplier"):
			self.assertFalse(
				frappe.db.exists(doctype, {"agency": agency} if doctype != "Travel Agency" else agency)
			)


class TestTripRequestList(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.db.rollback()

	def test_list_shows_the_trip_not_the_company(self):
		from crm.api.doc import get_data

		frappe.db.delete("CRM View Settings", {"dt": "CRM Deal", "is_standard": 1})
		frappe.get_doc(
			doctype="CRM Deal", destination="Hampi", travel_from="2027-02-01", travel_to="2027-02-03"
		).insert()
		data = get_data(doctype="CRM Deal", filters={}, order_by="modified desc", view={"view_type": "list"})
		keys = [column["key"] for column in data["columns"]]
		self.assertEqual(keys[:3], ["destination", "travel_from", "travel_to"])
		self.assertFalse({"organization", "annual_revenue"} & set(keys))
		row = next(row for row in data["data"] if row["destination"] == "Hampi")
		self.assertEqual(str(row["travel_from"]), "2027-02-01")

	def test_board_cards_show_the_destination(self):
		from frappe.model.base_document import get_controller

		settings = get_controller("CRM Deal").default_kanban_settings()
		self.assertEqual(settings["title_field"], "destination")
		self.assertNotIn("annual_revenue", settings["kanban_fields"])
