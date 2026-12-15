# Copyright (c) 2026, Navaneeth B and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class Trip(Document):
	@property
	def client_link(self):
		"""Where the client sees the itinerary and approves it; built when shown or sent."""
		from pranele_travel.itineraries import client_link

		return client_link(self.client_token) if self.client_token else None

	@client_link.setter
	def client_link(self, value):
		# an old stored value or a form's copy is ignored: the token decides the link
		pass

	def on_update(self):
		from pranele_travel.itineraries import record_version
		from pranele_travel.trip_updates import tell_about_changes

		record_version(self)
		tell_about_changes(self)

	def validate(self):
		if not self.client_token:
			self.client_token = frappe.generate_hash(length=32)
		if self.travel_to and self.travel_from and getdate(self.travel_to) < getdate(self.travel_from):
			frappe.throw(_("'To' cannot be before 'From'"))
		if self.quote and frappe.db.get_value("Travel Quote", self.quote, "deal") != self.deal:
			frappe.throw(_("Quote {0} is for another trip request").format(self.quote))
		self.check_assignments()

	def check_assignments(self):
		for row in self.assignments:
			label = _("Assignment {0}").format(row.idx)
			if row.day_date and self.travel_from and self.travel_to:
				if not getdate(self.travel_from) <= getdate(row.day_date) <= getdate(self.travel_to):
					frappe.throw(
						_("{0}: {1} is not a day of this trip").format(
							label, frappe.format(row.day_date, "Date")
						)
					)
			if row.supplier and frappe.db.get_value("Travel Supplier", row.supplier, "agency") != self.agency:
				frappe.throw(
					_("{0}: supplier {1} belongs to another agency").format(label, row.supplier),
					frappe.PermissionError,
				)
			if row.vehicle_number:
				row.vehicle_number = row.vehicle_number.strip().upper()

	def assignment_text(self, row) -> str:
		"""One line for the itinerary: name, phone, vehicle and its number."""
		vehicle = " ".join(filter(None, [row.vehicle_type, row.vehicle_number]))
		return ", ".join(filter(None, [row.person_name, row.phone, vehicle]))

	def assignments_on(self, day) -> list:
		return [row for row in self.assignments if row.day_date and str(row.day_date) == str(day)]
