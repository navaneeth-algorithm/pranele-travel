# Copyright (c) 2026, Navaneeth B and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from pranele_travel.pranele_travel.doctype.rate_contract.rate_contract import find_rate

OPTIONS = ("Budget", "Standard", "Premium")


class TravelQuote(Document):
	def before_insert(self):
		self.fill_from_deal()

	def fill_from_deal(self):
		"""Take the client, place, dates and party size from the trip request when left empty."""
		deal = frappe.db.get_value(
			"CRM Deal",
			self.deal,
			["destination", "travel_from", "travel_to", "adults", "children"],
			as_dict=True,
		)
		if not deal:
			return
		self.destination = self.destination or deal.destination
		self.travel_from = self.travel_from or deal.travel_from
		self.travel_to = self.travel_to or deal.travel_to
		if deal.adults and (not self.adults or self.adults == 1):
			self.adults = deal.adults
		if deal.children and not self.children:
			self.children = deal.children
		if not self.client:
			self.client = frappe.db.get_value(
				"CRM Contacts",
				{"parenttype": "CRM Deal", "parent": self.deal},
				"contact",
				order_by="is_primary desc, idx",
			)
		if not self.title:
			self.title = " ".join(filter(None, [self.destination, _("trip")])) if self.destination else None

	def validate(self):
		if self.travel_to and self.travel_from and getdate(self.travel_to) < getdate(self.travel_from):
			frappe.throw(_("'To' cannot be before 'From'"))
		self.check_same_agency("CRM Deal", self.deal)
		for line in self.lines:
			self.price_line(line)
		self.set_totals()

	def check_same_agency(self, doctype, name, label=None):
		"""Everything on a quote must belong to the quote's agency."""
		if not (self.agency and name):
			return
		if frappe.db.get_value(doctype, name, "agency") != self.agency:
			frappe.throw(
				_("{0} {1} belongs to another agency").format(_(label or doctype), name),
				frappe.PermissionError,
			)

	def price_line(self, line):
		row = _("Line {0}").format(line.idx)
		if line.price_source == "Supplier offer":
			if not line.supplier_offer:
				frappe.throw(_("{0}: pick the supplier offer").format(row))
			self.check_same_agency("Supplier Offer", line.supplier_offer)
			offer = frappe.db.get_value(
				"Supplier Offer", line.supplier_offer, ["supplier", "price"], as_dict=True
			)
			line.supplier = offer.supplier
			line.unit_cost = offer.price
		elif line.price_source == "Rate contract":
			if not line.supplier:
				frappe.throw(_("{0}: pick the supplier to look up its contract rate").format(row))
			contract_supplier = line.rate_contract and frappe.db.get_value(
				"Rate Contract", line.rate_contract, "supplier"
			)
			if not line.unit_cost or contract_supplier != line.supplier:
				day = str(line.service_date or self.travel_from or "")
				if not day:
					frappe.throw(_("{0}: give a date to look up the contract rate").format(row))
				rate = find_rate(line.supplier, line.service_type, day, line.description)
				if not rate["found"] and rate["reason"] == "no_rate" and line.description:
					# the line's wording rarely matches the contract's exactly
					rate = find_rate(line.supplier, line.service_type, day)
				if not rate["found"]:
					frappe.throw(
						_("{0}: {1}. Type the price by hand or ask the supplier.").format(
							row, rate["message"]
						)
					)
				line.rate_contract = rate["rate_contract"]
				line.unit_cost = rate["rate"]
		else:
			line.supplier_offer = None
			line.rate_contract = None
		self.check_same_agency("Travel Supplier", line.supplier, "Supplier")
		if flt(line.unit_cost) < 0 or flt(line.qty) < 0:
			frappe.throw(_("{0}: price and quantity cannot be negative").format(row))
		margin = flt(line.margin_percent) or flt(self.margin_percent)
		line.cost = flt(flt(line.qty) * flt(line.unit_cost), 2)
		line.sell_price = flt(line.cost * (1 + margin / 100), 2)

	def set_totals(self):
		"""Cost, selling price, margin and per-person price for Budget, Standard and Premium.

		A line marked All is in every option; a line marked with one option is only in that one.
		"""
		people = (self.adults or 0) + (self.children or 0)
		for option in OPTIONS:
			lines = [line for line in self.lines if line.option in ("All", option, None, "")]
			cost = flt(sum(flt(line.cost) for line in lines), 2)
			sell = flt(sum(flt(line.sell_price) for line in lines), 2)
			key = option.lower()
			self.set(f"{key}_cost", cost)
			self.set(f"{key}_sell", sell)
			self.set(f"{key}_margin", flt(sell - cost, 2))
			self.set(f"{key}_per_person", flt(sell / people, 2) if people else 0)

	def options_in_use(self) -> list[str]:
		"""The options this quote offers: the ones its lines name, or just Standard."""
		named = {line.option for line in self.lines if line.option in OPTIONS}
		return [o for o in OPTIONS if o in named] or ["Standard"]
