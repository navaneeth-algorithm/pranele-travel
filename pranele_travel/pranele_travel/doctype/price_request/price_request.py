# Copyright (c) 2026, Navaneeth B and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class PriceRequest(Document):
	def before_insert(self):
		self.fill_from_deal()

	def fill_from_deal(self):
		"""Take place, dates and party size from the trip request when left empty."""
		if not self.deal:
			return
		deal = frappe.db.get_value(
			"CRM Deal",
			self.deal,
			["destination", "travel_from", "travel_to", "adults", "children"],
			as_dict=True,
		)
		if not deal:
			return
		self.destination = self.destination or deal.destination
		self.date_from = self.date_from or deal.travel_from
		self.date_to = self.date_to or deal.travel_to
		if deal.adults and (not self.adults or self.adults == 1):
			self.adults = deal.adults
		if deal.children and not self.children:
			self.children = deal.children

	def validate(self):
		if self.date_to and getdate(self.date_to) < getdate(self.date_from):
			frappe.throw(_("'To' cannot be before 'From'"))
		seen = set()
		for row in self.suppliers:
			if row.supplier in seen:
				frappe.throw(_("{0} is listed twice").format(row.supplier_name or row.supplier))
			seen.add(row.supplier)
		self.check_supplier_agencies()
		self.check_suppliers_active()

	def check_suppliers_active(self):
		"""An inactive supplier can't be asked for new prices (rows already sent stay)."""
		before = self.get_doc_before_save()
		old = {row.supplier for row in before.suppliers} if before else set()
		for row in self.suppliers:
			if row.supplier not in old and not frappe.db.get_value("Travel Supplier", row.supplier, "active"):
				frappe.throw(_("{0} is marked inactive").format(row.supplier_name or row.supplier))

	def check_supplier_agencies(self):
		"""Only this agency's own suppliers can be asked for a price."""
		if not self.agency:
			return
		for row in self.suppliers:
			supplier_agency = frappe.db.get_value("Travel Supplier", row.supplier, "agency")
			if supplier_agency != self.agency:
				frappe.throw(
					_("{0} is not one of your agency's suppliers").format(row.supplier),
					frappe.PermissionError,
				)
