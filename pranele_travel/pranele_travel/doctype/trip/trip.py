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

		record_version(self)

	def validate(self):
		if not self.client_token:
			self.client_token = frappe.generate_hash(length=32)
		if self.travel_to and self.travel_from and getdate(self.travel_to) < getdate(self.travel_from):
			frappe.throw(_("'To' cannot be before 'From'"))
		if self.quote and frappe.db.get_value("Travel Quote", self.quote, "deal") != self.deal:
			frappe.throw(_("Quote {0} is for another trip request").format(self.quote))
