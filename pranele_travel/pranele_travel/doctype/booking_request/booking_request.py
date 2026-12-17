# Copyright (c) 2026, Navaneeth B and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_to_date, getdate, now_datetime


class BookingRequest(Document):
	@property
	def reply_link(self):
		"""The supplier's private page to confirm or decline; built when shown or sent."""
		from pranele_travel.bookings import reply_link

		return reply_link(self.token) if self.token else None

	@reply_link.setter
	def reply_link(self, value):
		# the token decides the link
		pass

	def before_insert(self):
		from pranele_travel.bookings import reply_hours

		self.fill_from_trip()
		self.token = frappe.generate_hash(length=32)
		self.status = self.status or "Requested"
		self.requested_on = now_datetime()
		if not self.reply_by:
			self.reply_by = add_to_date(self.requested_on, hours=reply_hours())

	def fill_from_trip(self):
		"""Dates come from the trip when left empty."""
		trip = frappe.db.get_value("Trip", self.trip, ["travel_from", "travel_to", "agency"], as_dict=True)
		if not trip:
			return
		self.date_from = self.date_from or trip.travel_from
		self.date_to = self.date_to or trip.travel_to
		self.agency = self.agency or trip.agency

	def validate(self):
		if self.date_to and getdate(self.date_to) < getdate(self.date_from):
			frappe.throw(_("'To' cannot be before 'From'"))
		if self.quantity is not None and self.quantity < 1:
			self.quantity = 1
		self.check_same_agency()
		if self.is_new() and not frappe.db.get_value("Travel Supplier", self.supplier, "active"):
			frappe.throw(_("{0} is marked inactive").format(self.supplier_name or self.supplier))
		self.check_reply()

	def check_same_agency(self):
		"""Only the trip's own agency's suppliers can be asked to book."""
		trip_agency = frappe.db.get_value("Trip", self.trip, "agency")
		supplier_agency = frappe.db.get_value("Travel Supplier", self.supplier, "agency")
		if trip_agency and supplier_agency != trip_agency:
			frappe.throw(
				_("{0} is not one of your agency's suppliers").format(self.supplier_name or self.supplier),
				frappe.PermissionError,
			)

	def check_reply(self):
		if self.status == "Confirmed":
			self.confirmation_number = (self.confirmation_number or "").strip()
			if not self.confirmation_number:
				frappe.throw(_("Please enter the supplier's confirmation number"))
		if self.status in ("Confirmed", "Declined"):
			self.replied_on = self.replied_on or now_datetime()
			# answered: nothing left to chase
			self.late = 0
		else:
			self.replied_on = None
