import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_to_date, now_datetime

from pranele_travel.pranele_travel.doctype.travel_supplier.test_travel_supplier import (
	make_agency,
	make_supplier,
)
from pranele_travel.price_requests import (
	get_comparison,
	mark_no_reply,
	pick_offer,
	public_request_details,
	send_request,
	submit_offer,
)
from pranele_travel.test_roles import make_user


class TestPriceRequests(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.owner = make_user("owner.pr@example.com")
		self.staff = make_user("staff.pr@example.com")
		self.agency = make_agency("Prices Agency", self.owner, self.staff).name
		frappe.set_user(self.staff)
		self.hotels = [
			make_supplier("Coorg Hills Resort", "Hotel", "Madikeri", email="hills@example.com").name,
			make_supplier("River View Homestay", "Homestay", "Madikeri", whatsapp="+91 90000 11111").name,
			make_supplier("Misty Woods", "Resort", "Madikeri", email="misty@example.com").name,
		]
		self.request = frappe.get_doc(
			doctype="Price Request",
			service_type="Room",
			destination="Madikeri",
			date_from="2027-01-10",
			date_to="2027-01-13",
			adults=2,
			children=2,
			details="2 Deluxe rooms, breakfast",
			reply_by=add_to_date(now_datetime(), hours=24),
			suppliers=[{"supplier": s} for s in self.hotels],
		).insert()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.flags.in_test = True
		frappe.db.rollback()

	def tokens(self):
		self.request.reload()
		return {row.supplier: row.token for row in self.request.suppliers}

	def test_send_gives_each_supplier_a_private_link(self):
		sent = send_request(self.request.name)
		self.assertEqual(len(sent), 3)
		tokens = self.tokens()
		self.assertEqual(len(set(tokens.values())), 3)
		self.assertEqual(self.request.status, "Waiting for offers")
		by_supplier = {s["supplier"]: s for s in sent}
		# no outgoing email on the test site: sending still works, with links to share
		self.assertIn("/supplier-offer?token=", by_supplier[self.hotels[0]]["reply_link"])
		self.assertIn("wa.me/919000011111", by_supplier[self.hotels[1]]["whatsapp_link"])
		# the supplier sees the request but not the client
		details = public_request_details(tokens[self.hotels[0]])
		self.assertEqual(details["destination"], "Madikeri")
		self.assertNotIn("client", details)

	def test_offers_ranked_cheapest_first_and_no_reply(self):
		send_request(self.request.name)
		tokens = self.tokens()
		frappe.set_user("Guest")
		submit_offer(tokens[self.hotels[0]], 18000, "Breakfast included")
		submit_offer(tokens[self.hotels[2]], 15500)
		frappe.set_user(self.staff)

		comparison = get_comparison(self.request.name)
		self.assertEqual([o.supplier for o in comparison["offers"]], [self.hotels[2], self.hotels[0]])
		self.assertEqual([w["supplier"] for w in comparison["waiting"]], [self.hotels[1]])

		frappe.set_user("Administrator")
		frappe.db.set_value(
			"Price Request", self.request.name, "reply_by", add_to_date(now_datetime(), hours=-1)
		)
		mark_no_reply()
		frappe.set_user(self.staff)
		self.assertEqual(get_comparison(self.request.name)["waiting"][0]["status"], "No reply")

	def test_one_sealed_offer_per_supplier(self):
		send_request(self.request.name)
		token = self.tokens()[self.hotels[0]]
		frappe.set_user("Guest")
		submit_offer(token, 18000)
		with self.assertRaises(frappe.ValidationError):
			submit_offer(token, 15000)

	def test_no_offer_after_reply_time(self):
		send_request(self.request.name)
		token = self.tokens()[self.hotels[0]]
		frappe.set_user("Administrator")
		frappe.db.set_value(
			"Price Request", self.request.name, "reply_by", add_to_date(now_datetime(), hours=-1)
		)
		frappe.set_user("Guest")
		with self.assertRaises(frappe.ValidationError):
			submit_offer(token, 18000)

	def test_bad_link_refused(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			submit_offer("x" * 32, 18000)
		self.assertIsNone(public_request_details("x" * 32))

	def test_phone_offer_and_pick(self):
		send_request(self.request.name)
		phone_offer = frappe.get_doc(
			doctype="Supplier Offer",
			price_request=self.request.name,
			supplier=self.hotels[1],
			price=14000,
			received_via="Phone",
		).insert()
		self.assertEqual(phone_offer.agency, self.agency)
		token = self.tokens()[self.hotels[0]]
		frappe.set_user("Guest")
		submit_offer(token, 18000)
		frappe.set_user(self.staff)

		pick_offer(self.request.name, phone_offer.name)
		self.request.reload()
		self.assertEqual(self.request.chosen_offer, phone_offer.name)
		self.assertEqual(self.request.chosen_price, 14000)
		self.assertEqual(self.request.status, "Closed")
		statuses = {
			o.supplier: o.status
			for o in frappe.get_all(
				"Supplier Offer", {"price_request": self.request.name}, ["supplier", "status"]
			)
		}
		self.assertEqual(statuses, {self.hotels[1]: "Chosen", self.hotels[0]: "Not chosen"})

	def test_offer_only_from_asked_supplier(self):
		outsider = make_supplier("Other Hotel", "Hotel", "Madikeri").name
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc(
				doctype="Supplier Offer", price_request=self.request.name, supplier=outsider, price=100
			).insert()

	def test_request_filled_from_trip_request(self):
		frappe.set_user("Administrator")
		deal = frappe.get_doc(
			doctype="CRM Deal",
			destination="Chikmagalur",
			travel_from="2027-02-01",
			travel_to="2027-02-04",
			adults=4,
			children=1,
			agency=self.agency,
		).insert(ignore_permissions=True)
		frappe.set_user(self.owner)
		request = frappe.get_doc(
			doctype="Price Request",
			deal=deal.name,
			service_type="Taxi per day",
			details="Innova for 3 days",
			reply_by=add_to_date(now_datetime(), hours=24),
			suppliers=[{"supplier": self.hotels[0]}],
		).insert()
		self.assertEqual(
			(request.destination, str(request.date_from), request.adults, request.children, request.agency),
			("Chikmagalur", "2027-02-01", 4, 1, self.agency),
		)

	def test_other_agency_cannot_see_request(self):
		frappe.set_user("Administrator")
		other = make_user("staff.pr2@example.com")
		make_agency("Prices Agency 2", make_user("owner.pr2@example.com"), other)
		frappe.set_user(other)
		self.assertFalse(frappe.has_permission("Price Request", "read", self.request.name))

	def test_reply_page_shows_the_request(self):
		from frappe.website.serve import get_response

		send_request(self.request.name)
		token = self.tokens()[self.hotels[0]]
		frappe.set_user("Guest")
		frappe.form_dict.token = token
		html = get_response("supplier-offer").get_data(as_text=True)
		self.assertIn("2 Deluxe rooms, breakfast", html)
		self.assertNotIn("This link is not valid", html)
		frappe.form_dict.token = "x" * 32
		self.assertIn("This link is not valid", get_response("supplier-offer").get_data(as_text=True))

	def test_cannot_ask_another_agencys_supplier(self):
		frappe.set_user("Administrator")
		other_owner = make_user("owner.pr3@example.com")
		make_agency("Prices Agency 3", other_owner, make_user("staff.pr3@example.com"))
		frappe.set_user(other_owner)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc(
				doctype="Price Request",
				service_type="Room",
				destination="Madikeri",
				date_from="2027-01-10",
				suppliers=[{"supplier": self.hotels[0]}],
			).insert()

	def test_inactive_supplier_not_asked(self):
		# #84
		from frappe.desk.search import search_link

		closed = make_supplier("Closed Lodge", "Hotel", "Madikeri", active=0).name
		found = [r["value"] for r in search_link("Travel Supplier", "Closed", filters=[["Travel Supplier", "active", "=", 1]])]
		self.assertNotIn(closed, found)
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc(
				doctype="Price Request",
				service_type="Room",
				destination="Madikeri",
				date_from="2027-01-10",
				details="1 room",
				suppliers=[{"supplier": closed}],
			).insert()
		# a supplier made inactive after being asked stays on the request
		frappe.db.set_value("Travel Supplier", self.hotels[0], "active", 0)
		self.request.reload()
		self.request.details = "2 Deluxe rooms, breakfast, early check-in"
		self.request.save()

	def test_reply_by_is_optional_and_set_on_send(self):
		self.request.db_set("reply_by", None)
		send_request(self.request.name)
		self.request.reload()
		self.assertTrue(self.request.reply_by)
