# Copyright (c) 2026, Navaneeth B and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, get_url, getdate

from pranele_travel.pranele_travel.doctype.rate_contract.rate_contract import find_rate

OPTIONS = ("Budget", "Standard", "Premium")


def client_link(token: str) -> str:
	return get_url(f"/quote?token={token}")


class TravelQuote(Document):
	def before_insert(self):
		self.fill_from_deal()
		if not self.client_token:
			# one private link for the client, shared by every version of this quote
			self.client_token = frappe.generate_hash(length=32)

	@property
	def client_link(self):
		"""Built when shown or sent, so it uses the site's address at that moment."""
		return client_link(self.client_token) if self.client_token else None

	@client_link.setter
	def client_link(self, value):
		# an old stored value or a form's copy is ignored: the token decides the link
		pass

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
		self.check_not_replaced()
		if self.travel_to and self.travel_from and getdate(self.travel_to) < getdate(self.travel_from):
			frappe.throw(_("'To' cannot be before 'From'"))
		self.check_same_agency("CRM Deal", self.deal)
		for line in self.lines:
			self.count_travellers(line)
			self.price_line(line)
		self.set_totals()

	def check_not_replaced(self):
		"""A replaced version stays as it was sent; changes go into the latest version."""
		if self.is_new() or self.flags.replacing:
			return
		if frappe.db.get_value("Travel Quote", self.name, "status") == "Replaced":
			frappe.throw(
				_("Version {0} was replaced by {1}. Make your changes there.").format(
					self.version, self.replaced_by
				)
			)

	def check_same_agency(self, doctype, name, label=None):
		"""Everything on a quote must belong to the quote's agency."""
		if not (self.agency and name):
			return
		if frappe.db.get_value(doctype, name, "agency") != self.agency:
			frappe.throw(
				_("{0} {1} belongs to another agency").format(_(label or doctype), name),
				frappe.PermissionError,
			)

	def travellers(self):
		return (self.adults or 0) + (self.children or 0) or 1

	def count_travellers(self, line):
		"""A per-traveller line follows the quote's head count, also after it changes."""
		if line.per_traveller:
			line.qty = flt(line.qty_per_traveller or 1) * self.travellers()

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
			day = str(line.service_date or self.travel_from or "")
			if not day:
				frappe.throw(_("{0}: give a date to look up the contract rate").format(row))
			# look the rate up again whenever what it depends on changes
			key = "|".join([line.supplier, line.service_type or "", day, line.description or ""])
			if not line.unit_cost or not line.rate_contract or line.rate_key != key:
				rate = find_rate(line.supplier, line.service_type, day, line.description)
				if not rate["found"] and rate["reason"] == "no_rate" and line.description:
					# the line's wording rarely matches the contract's exactly
					rate = find_rate(line.supplier, line.service_type, day)
				if not rate["found"]:
					message = rate["message"]
					if rate["reason"] != "blackout":
						message += ". " + _("Type the price by hand or ask the supplier.")
					frappe.throw(_("{0}: {1}").format(row, message))
				line.rate_contract = rate["rate_contract"]
				line.unit_cost = rate["rate"]
				line.rate_key = key
		else:
			line.supplier_offer = None
			line.rate_contract = None
			line.rate_key = None
		self.check_same_agency("Travel Supplier", line.supplier, "Supplier")
		if flt(line.unit_cost) < 0 or flt(line.qty) < 0:
			frappe.throw(_("{0}: price and quantity cannot be negative").format(row))
		margin = flt(line.margin_percent) if line.own_margin else flt(self.margin_percent)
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
		"""The options this quote offers: the ones its lines name, plus Standard when some
		lines are in every option (the base trip without the extras of the other options)."""
		named = {line.option for line in self.lines if line.option in OPTIONS}
		if not named or any(line.option in ("All", None, "") for line in self.lines):
			named.add("Standard")
		return [o for o in OPTIONS if o in named]


STATUS_CHANGES = {"Sent": ("Draft",), "Accepted": ("Draft", "Sent")}


@frappe.whitelist()
def new_version(quote: str) -> str:
	"""Copy a quote into its next version; the old one is kept and marked Replaced."""
	old = frappe.get_doc("Travel Quote", quote)
	old.check_permission("write")
	if old.status == "Replaced":
		frappe.throw(_("Version {0} was already replaced by {1}").format(old.version, old.replaced_by))
	new = frappe.copy_doc(old)
	new.version = (old.version or 1) + 1
	new.replaces = old.name
	new.status = "Draft"
	new.client_token = old.client_token
	new.insert()
	old.flags.replacing = True
	old.db_set({"status": "Replaced", "replaced_by": new.name})
	old.add_comment("Info", _("Replaced by version {0} ({1})").format(new.version, new.name))
	return new.name


@frappe.whitelist()
def set_status(quote: str, status: str) -> str:
	"""Mark a quote Sent or Accepted."""
	doc = frappe.get_doc("Travel Quote", quote)
	doc.check_permission("write")
	if doc.status not in STATUS_CHANGES.get(status, ()):
		frappe.throw(_("A {0} quote cannot be marked {1}").format(_(doc.status), _(status)))
	doc.db_set("status", status)
	return status


@frappe.whitelist()
def get_versions(quote: str) -> list[dict]:
	"""Every version of this quote, oldest first."""
	doc = frappe.get_doc("Travel Quote", quote)
	doc.check_permission("read")
	first = doc
	seen = {doc.name}
	while first.replaces and first.replaces not in seen:
		first = frappe.get_doc("Travel Quote", first.replaces)
		seen.add(first.name)
	versions = []
	current = first
	while current:
		versions.append(
			{
				"name": current.name,
				"version": current.version,
				"status": current.status,
				"standard_sell": current.standard_sell,
				"modified": current.modified,
			}
		)
		nxt = current.replaced_by
		current = (
			frappe.get_doc("Travel Quote", nxt) if nxt and nxt not in {v["name"] for v in versions} else None
		)
	return versions
