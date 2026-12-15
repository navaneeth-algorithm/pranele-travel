# Copyright (c) 2026, Navaneeth B and contributors
# For license information, please see license.txt

from frappe.model.document import Document
from frappe.utils import now_datetime


class AgencyApplication(Document):
	def before_insert(self):
		self.status = "Pending"
		self.applied_on = now_datetime()

	def validate(self):
		from pranele_travel.agency_signup import missing_documents

		self.email = (self.email or "").strip().lower()
		self.missing_documents = "\n".join(missing_documents(self))
