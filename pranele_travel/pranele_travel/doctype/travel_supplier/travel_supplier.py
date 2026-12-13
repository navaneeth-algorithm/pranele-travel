# Copyright (c) 2026, Navaneeth B and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class TravelSupplier(Document):
	def validate(self):
		self.supplier_name = (self.supplier_name or "").strip()
		self.validate_duplicate()

	def validate_duplicate(self):
		"""One agency shouldn't have the same supplier twice in the same place."""
		duplicate = frappe.db.get_value(
			"Travel Supplier",
			{
				"supplier_name": self.supplier_name,
				"city": self.city,
				"agency": self.agency,
				"name": ("!=", self.name),
			},
		)
		if duplicate:
			frappe.throw(
				_("{0} in {1} is already in your suppliers").format(self.supplier_name, self.city or "-"),
				title=_("Already added"),
			)


@frappe.whitelist()
def search_suppliers(
	supplier_type: str | None = None, city: str | None = None, include_inactive: bool = False
):
	"""Suppliers of this agency by type and place; inactive ones only when asked."""
	filters = {}
	if supplier_type:
		filters["supplier_type"] = supplier_type
	if city:
		filters["city"] = ["like", f"%{city}%"]
	if not frappe.utils.cint(include_inactive):
		filters["active"] = 1
	return frappe.get_list(
		"Travel Supplier",
		filters=filters,
		fields=["name", "supplier_name", "supplier_type", "city", "phone", "whatsapp", "active"],
		order_by="supplier_name asc",
		limit=0,
	)
