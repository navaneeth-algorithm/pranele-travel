# Copyright (c) 2026, Navaneeth B and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import formatdate, getdate


class RateContract(Document):
	def validate(self):
		if getdate(self.valid_to) < getdate(self.valid_from):
			frappe.throw(_("Valid to cannot be before valid from"))
		for row in self.rates:
			if bool(row.season_from) != bool(row.season_to):
				frappe.throw(_("Row {0}: give both season dates, or neither").format(row.idx))
			if row.season_from and getdate(row.season_to) < getdate(row.season_from):
				frappe.throw(_("Row {0}: season end is before season start").format(row.idx))
		for row in self.blackout_dates:
			if getdate(row.to_date) < getdate(row.from_date):
				frappe.throw(_("Blackout row {0}: end is before start").format(row.idx))


def in_range(day, start, end) -> bool:
	return getdate(start) <= day <= getdate(end)


@frappe.whitelist()
def find_rate(
	supplier: str,
	service_type: str,
	date: str,
	description: str | None = None,
	meal_plan: str | None = None,
) -> dict:
	"""The contracted rate for a service on a date.

	Returns {"found": True, "rate", "rate_contract", "rate_line", "season"} or
	{"found": False, "reason": "no_contract" | "expired" | "blackout" | "no_rate", "message"}.
	When contracts overlap, the newest one (latest start, then latest created) wins. When a
	price is missing the agent types one by hand or asks the supplier (piece 25).
	"""
	day = getdate(date)
	contracts = frappe.get_list(
		"Rate Contract",
		filters={"supplier": supplier},
		fields=["name", "valid_from", "valid_to"],
		order_by="valid_from desc, creation desc",
		limit=0,
	)
	if not contracts:
		return not_found("no_contract", _("No rate contract with this supplier"))

	current = [c for c in contracts if in_range(day, c.valid_from, c.valid_to)]
	if not current:
		last = max(contracts, key=lambda c: getdate(c.valid_to))
		return not_found(
			"expired",
			_("No contract covers {0}. The latest ran until {1}").format(
				formatdate(day), formatdate(last.valid_to)
			),
		)

	blacked_out = None
	for contract in current:
		doc = frappe.get_doc("Rate Contract", contract.name)
		blackout = next((b for b in doc.blackout_dates if in_range(day, b.from_date, b.to_date)), None)
		if blackout:
			blacked_out = blacked_out or blackout
			continue
		line = pick_line(doc.rates, day, service_type, description, meal_plan)
		if line:
			return {
				"found": True,
				"rate": line.rate,
				"rate_contract": doc.name,
				"rate_line": line.name,
				"season": line.season,
			}

	if blacked_out:
		return not_found(
			"blackout",
			_("{0} is a blackout date ({1}). Ask the supplier for a price").format(
				formatdate(day), blacked_out.reason or _("no reason given")
			),
		)
	return not_found("no_rate", _("The contract has no rate for this service on {0}").format(formatdate(day)))


def pick_line(lines, day, service_type, description=None, meal_plan=None):
	"""Lines for this service; a line for the exact season beats an all-year line."""
	matches = [
		row
		for row in lines
		if row.service_type == service_type
		and (not description or (row.description or "").lower() == description.lower())
		and (not meal_plan or row.meal_plan == meal_plan)
		and (not row.season_from or in_range(day, row.season_from, row.season_to))
	]
	matches.sort(key=lambda row: 0 if row.season_from else 1)
	return matches[0] if matches else None


def not_found(reason, message):
	return {"found": False, "reason": reason, "message": message}
