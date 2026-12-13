# Copyright (c) 2026, Navaneeth B and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class SupplierOffer(Document):
	def validate(self):
		asked = frappe.db.exists(
			"Price Request Supplier",
			{"parent": self.price_request, "parenttype": "Price Request", "supplier": self.supplier},
		)
		if not asked:
			frappe.throw(
				_("{0} was not asked in this price request").format(self.supplier_name or self.supplier)
			)
		other = frappe.db.get_value(
			"Supplier Offer",
			{"price_request": self.price_request, "supplier": self.supplier, "name": ("!=", self.name)},
		)
		if other:
			frappe.throw(_("{0} has already sent an offer ({1})").format(self.supplier_name, other))
		if self.is_new() and frappe.db.get_value("Price Request", self.price_request, "status") == "Closed":
			frappe.throw(_("This price request is closed"))
