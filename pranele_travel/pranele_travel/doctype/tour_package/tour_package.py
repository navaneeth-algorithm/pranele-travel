# Copyright (c) 2026, Navaneeth B and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class TourPackage(Document):
	def validate(self):
		for number, day in enumerate(self.days, start=1):
			day.day_number = number
		self.nights = max(len(self.days) - 1, 0)
		for line in self.inclusions:
			if (line.day or 1) < 1 or (self.days and line.day > len(self.days)):
				frappe.throw(_("Inclusion {0}: the package has no day {1}").format(line.idx, line.day))
			if (
				line.supplier
				and frappe.db.get_value("Travel Supplier", line.supplier, "agency") != self.agency
			):
				frappe.throw(
					_("Supplier {0} belongs to another agency").format(line.supplier), frappe.PermissionError
				)
		if self.pricing == "From supplier rates" and not self.inclusions:
			frappe.throw(_("Add what's included, so the price can come from the supplier rates"))
