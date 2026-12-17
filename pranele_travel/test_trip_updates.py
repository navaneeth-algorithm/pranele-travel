from unittest.mock import patch

import frappe
from frappe.utils import add_days, getdate, nowdate

from pranele_travel.pranele_travel.doctype.travel_supplier.test_travel_supplier import make_agency
from pranele_travel.test_quotes import QuoteTestCase
from pranele_travel.test_roles import make_user
from pranele_travel.trip_updates import messages_for_trip, send_now, send_trip_updates

PDF = {"fname": "itinerary.pdf", "fcontent": b"%PDF"}


class TestTripUpdates(QuoteTestCase):
	def setUp(self):
		super().setUp()
		self.today = getdate(nowdate())

	def make_client(self, consent=1):
		frappe.set_user("Administrator")
		return (
			frappe.get_doc(
				doctype="Contact",
				first_name="Munchi",
				email_ids=[{"email_id": "munchi@example.com", "is_primary": 1}],
				consent_messages=consent,
				agency=self.agency,
			)
			.insert(ignore_permissions=True)
			.name
		)

	def make_trip(self, start_in_days, consent=1):
		client = self.make_client(consent)
		start = add_days(self.today, start_in_days)
		trip = frappe.get_doc(
			doctype="Trip",
			deal=self.deal.name,
			agency=self.agency,
			client=client,
			destination="Coorg",
			travel_from=start,
			travel_to=add_days(start, 2),
			itinerary=[
				{"day_date": start, "title": "Arrive in Madikeri", "hotel": "Coorg Hills Resort"},
				{
					"day_date": add_days(start, 1),
					"title": "Abbey Falls",
					"sightseeing": "Abbey Falls, Raja's Seat",
				},
				{"day_date": add_days(start, 2), "title": "Leave"},
			],
			assignments=[
				{
					"day_date": start,
					"role": "Driver",
					"supplier": self.taxi,
					"person_name": "Ravi",
					"phone": "+91 98450 11111",
					"vehicle_type": "Innova",
					"vehicle_number": "ka 12 ab 3456",
				},
				{
					"day_date": add_days(start, 1),
					"role": "Driver",
					"person_name": "Ravi",
					"phone": "+91 98450 11111",
				},
			],
		).insert(ignore_permissions=True)
		frappe.set_user(self.staff)
		return trip

	def messages(self, trip):
		return frappe.get_all(
			"Traveller Message",
			filters={"trip": trip},
			fields=["kind", "for_date", "status", "message", "recipient", "agency"],
			order_by="creation asc",
		)

	def run_job(self):
		frappe.set_user("Administrator")
		with (
			patch("pranele_travel.trip_updates.frappe.sendmail") as sendmail,
			patch("pranele_travel.trip_updates.frappe.attach_print", return_value=PDF),
		):
			send_trip_updates(any_hour=True)
		frappe.set_user(self.staff)
		return sendmail

	def test_trip_tomorrow_gets_start_pack_with_driver_once(self):
		trip = self.make_trip(1)
		sendmail = self.run_job()
		self.assertEqual(sendmail.call_count, 1)
		self.assertEqual(sendmail.call_args.kwargs["recipients"], ["munchi@example.com"])
		self.assertEqual(sendmail.call_args.kwargs["attachments"], [PDF])
		[message] = self.messages(trip.name)
		self.assertEqual(message.kind, "Trip-start pack")
		self.assertEqual(message.status, "Queued")
		self.assertEqual(message.agency, self.agency)
		self.assertIn("Driver: Ravi, +91 98450 11111, Innova KA 12 AB 3456", message.message)
		self.assertIn("/itinerary?token=", message.message)
		# the hourly job doesn't send it twice
		self.assertEqual(self.run_job().call_count, 0)

	def test_no_consent_nothing_sent(self):
		trip = self.make_trip(1, consent=0)
		self.assertEqual(self.run_job().call_count, 0)
		self.assertEqual(self.messages(trip.name), [])
		self.assertRaises(frappe.ValidationError, send_now, trip.name, "Trip-start pack")

	def test_daily_plan_on_a_trip_day(self):
		trip = self.make_trip(-1)  # today is day 2
		self.run_job()
		[message] = self.messages(trip.name)
		self.assertEqual(message.kind, "Daily plan")
		self.assertEqual(getdate(message.for_date), self.today)
		self.assertIn("Day 2: Abbey Falls", message.message)
		self.assertIn("Raja's Seat", message.message)
		self.assertIn("Driver: Ravi", message.message)

	def test_not_before_the_set_hour(self):
		self.make_trip(-1)
		frappe.db.set_single_value("Travel CRM Settings", "daily_plan_hour", 23)
		frappe.set_user("Administrator")
		with (
			patch("pranele_travel.trip_updates.now_datetime") as now,
			patch("pranele_travel.trip_updates.frappe.sendmail") as sendmail,
		):
			now.return_value.hour = 6
			send_trip_updates()
		self.assertEqual(sendmail.call_count, 0)

	def test_one_message_per_change_during_the_trip(self):
		trip = self.make_trip(-1)
		trip.reload()
		with patch("pranele_travel.trip_updates.frappe.sendmail") as sendmail:
			# a change to tomorrow's plan and today's driver, saved once
			trip.itinerary[2].title = "Leave after breakfast"
			trip.assignments[1].person_name = "Suresh"
			trip.assignments[1].phone = "+91 98450 22222"
			trip.save()
			# a change to a day already over says nothing
			trip.itinerary[0].hotel = "Misty Woods"
			trip.save()
		self.assertEqual(sendmail.call_count, 1)
		[message] = self.messages(trip.name)
		self.assertEqual(message.kind, "Change")
		self.assertIn("Leave after breakfast", message.message)
		self.assertIn("Driver: Suresh, +91 98450 22222", message.message)

	def test_send_now_and_other_agency(self):
		trip = self.make_trip(5)
		with (
			patch("pranele_travel.trip_updates.frappe.sendmail"),
			patch("pranele_travel.trip_updates.frappe.attach_print", return_value=PDF),
		):
			first = send_now(trip.name, "Trip-start pack")
			self.assertEqual(first["status"], "Queued")
			# sending again by hand makes a fresh pack with today's details
			frappe.db.set_value("Travel Agency", self.agency, "phone", "8765656754")
			second = send_now(trip.name, "Trip-start pack")
		self.assertNotEqual(first["name"], second["name"])
		self.assertIn("8765656754", frappe.db.get_value("Traveller Message", second["name"], "message"))
		self.assertRaises(frappe.ValidationError, send_now, trip.name, "Daily plan")
		name = first["name"]
		frappe.set_user("Administrator")
		other = make_user("staff.tu2@example.com")
		make_agency("Updates Agency 2", make_user("owner.tu2@example.com"), other)
		frappe.set_user(other)
		self.assertFalse(frappe.has_permission("Traveller Message", "read", name))
		self.assertRaises(frappe.PermissionError, send_now, trip.name, "Trip-start pack")
		self.assertRaises(frappe.PermissionError, messages_for_trip, trip.name)
		frappe.set_user(self.owner)
		sent = messages_for_trip(trip.name)
		self.assertEqual([m.name for m in sent], [second["name"], first["name"]])
		self.assertEqual(sent[0].kind, "Trip-start pack")
