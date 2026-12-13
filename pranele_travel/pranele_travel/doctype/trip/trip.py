# Copyright (c) 2026, Navaneeth B and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class Trip(Document):
	def validate(self):
		if self.travel_to and self.travel_from and getdate(self.travel_to) < getdate(self.travel_from):
			frappe.throw(_("'To' cannot be before 'From'"))
		if self.quote and frappe.db.get_value("Travel Quote", self.quote, "deal") != self.deal:
			frappe.throw(_("Quote {0} is for another trip request").format(self.quote))
