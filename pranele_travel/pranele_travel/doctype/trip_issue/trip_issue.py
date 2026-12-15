# Copyright (c) 2026, Navaneeth B and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime


class TripIssue(Document):
	"""A traveller's concern during or about a trip, open until someone resolves it."""

	def validate(self):
		if self.status == "Resolved":
			if not (self.resolution or "").strip():
				frappe.throw(_("Please write what was done to resolve it"))
			self.resolved_on = self.resolved_on or now_datetime()
		else:
			self.resolved_on = None
