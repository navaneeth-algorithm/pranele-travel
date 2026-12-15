import frappe
from frappe.utils import add_to_date, now_datetime

from pranele_travel.bookings import (
	bookings_for_trip,
	flag_late_replies,
	public_booking,
	reply_to_booking,
	request_booking,
	send_booking_request,
)
from pranele_travel.pranele_travel.doctype.travel_supplier.test_travel_supplier import (
	make_agency,
	make_supplier,
)
from pranele_travel.test_quotes import QuoteTestCase
from pranele_travel.test_roles import make_user


class TestBookingRequests(QuoteTestCase):
	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		self.trip = frappe.get_doc(
			doctype="Trip",
			deal=self.deal.name,
			agency=self.agency,
			destination="Coorg",
			travel_from="2027-01-10",
			travel_to="2027-01-13",
			adults=4,
		).insert(ignore_permissions=True)
		frappe.db.set_value("Travel Supplier", self.hotel, "email", "hills@example.com")
		frappe.db.set_value("Travel Supplier", self.taxi, "whatsapp", "+91 90000 22222")
		frappe.set_user(self.owner)

	def booking(self, supplier, **kwargs):
		kwargs.setdefault("service_type", "Room")
		return frappe.get_doc(
			doctype="Booking Request", trip=self.trip.name, supplier=supplier, **kwargs
		).insert()

	def as_guest(self, fn, *args, **kwargs):
		frappe.set_user("Guest")
		try:
			return fn(*args, **kwargs)
		finally:
			frappe.set_user(self.owner)

	def test_request_takes_trip_dates_agency_and_reply_time(self):
		frappe.db.set_single_value("Travel CRM Settings", "booking_reply_hours", 6)
		doc = self.booking(self.hotel, quantity=2, details="Deluxe, breakfast")
		self.assertEqual(str(doc.date_from), "2027-01-10")
		self.assertEqual(str(doc.date_to), "2027-01-13")
		self.assertEqual(doc.agency, self.agency)
		self.assertEqual(doc.status, "Requested")
		hours = (doc.reply_by - doc.requested_on).total_seconds() / 3600
		self.assertAlmostEqual(hours, 6, places=2)
		self.assertIn("/booking-reply?token=", doc.reply_link)

	def test_two_rooms_confirmed_by_supplier_link(self):
		sent = request_booking(self.trip.name, self.hotel, "Room", quantity=2, details="Deluxe")
		self.assertIsNone(sent["whatsapp_link"])
		token = frappe.db.get_value("Booking Request", sent["name"], "token")
		# the supplier sees the booking but not the client or prices
		details = self.as_guest(public_booking, token)
		self.assertEqual(details["quantity"], 2)
		self.assertEqual(details["adults"], 4)
		self.assertNotIn("client", details)
		# confirming needs a number
		self.assertRaises(frappe.ValidationError, self.as_guest, reply_to_booking, token, "Confirmed", "")
		self.as_guest(reply_to_booking, token, "Confirmed", " CH-4471 ", "See you")
		doc = frappe.get_doc("Booking Request", sent["name"])
		self.assertEqual(doc.status, "Confirmed")
		self.assertEqual(doc.confirmation_number, "CH-4471")
		self.assertTrue(doc.replied_on)
		# only one answer
		self.assertRaises(frappe.ValidationError, self.as_guest, reply_to_booking, token, "Declined")
		self.assertTrue(
			frappe.db.exists("Notification Log", {"document_name": doc.name, "for_user": self.owner})
		)

	def test_unanswered_request_is_flagged_late(self):
		answered = self.booking(self.hotel)
		answered.status = "Confirmed"
		answered.confirmation_number = "A1"
		answered.save()
		waiting = self.booking(self.taxi, service_type="Taxi")
		sent = send_booking_request(waiting.name)
		self.assertIn("wa.me/919000022222", sent["whatsapp_link"])
		for doc in (answered, waiting):
			frappe.db.set_value(
				"Booking Request", doc.name, "reply_by", add_to_date(now_datetime(), hours=-1)
			)
		fresh = self.booking(self.taxi, service_type="Taxi")
		flag_late_replies()
		self.assertEqual(frappe.db.get_value("Booking Request", waiting.name, "late"), 1)
		self.assertEqual(frappe.db.get_value("Booking Request", answered.name, "late"), 0)
		self.assertEqual(frappe.db.get_value("Booking Request", fresh.name, "late"), 0)
		rows = {r.name: r for r in bookings_for_trip(self.trip.name)}
		self.assertEqual(len(rows), 3)
		self.assertTrue(rows[waiting.name].late)
		# a late answer is still taken, and clears the flag
		token = frappe.db.get_value("Booking Request", waiting.name, "token")
		self.as_guest(reply_to_booking, token, "Declined", notes="Fully booked")
		self.assertEqual(
			frappe.db.get_value("Booking Request", waiting.name, ["status", "late"]), ("Declined", 0)
		)

	def test_answer_typed_in_by_staff_needs_number(self):
		frappe.set_user(self.staff)
		doc = self.booking(self.hotel)
		doc.status = "Confirmed"
		self.assertRaises(frappe.ValidationError, doc.save)

	def test_bad_link_and_other_agency(self):
		self.assertIsNone(self.as_guest(public_booking, "x" * 32))
		self.assertRaises(frappe.PermissionError, self.as_guest, reply_to_booking, "x" * 32, "Confirmed", "1")
		doc = self.booking(self.hotel)
		frappe.set_user("Administrator")
		other = make_user("staff.bk2@example.com")
		make_agency("Booking Agency 2", make_user("owner.bk2@example.com"), other)
		frappe.set_user(other)
		self.assertFalse(frappe.has_permission("Booking Request", "read", doc.name))
		foreign = make_supplier("Other Town Hotel", "Hotel", "Mysuru").name
		frappe.set_user(self.owner)
		self.assertRaises(frappe.PermissionError, self.booking, foreign)

	def test_reply_page_keeps_token_and_its_script(self):
		import re

		from frappe.website.serve import get_response

		doc = self.booking(self.hotel)
		frappe.set_user("Guest")
		frappe.local.form_dict = frappe._dict(token=doc.token)
		html = get_response("booking-reply").get_data(as_text=True)
		frappe.set_user(self.owner)
		# the form never submits itself (which would drop the token from the address)
		self.assertIn('onsubmit="return false"', html)
		script = next(s for s in re.findall(r"<script>(.*?)</script>", html, re.S) if "reply_to_booking" in s)
		self.assertIn(doc.token, script)
		# texts are put in as JSON strings, so an apostrophe can't break the script
		self.assertIn('"Thank you. We have noted that you can\\u0027t take it."', script)
		with open("/tmp/booking_reply_script.js", "w") as f:
			f.write(script)
