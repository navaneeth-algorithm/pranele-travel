"""The Pranele travel agent in Flow, the AI assistant built into Frappe.

It sits where Flow sits in Frappe CRM: the Flow item in the sidebar (Ctrl+I) opens a chat beside
the record. People pick "Pranele Travel" there. Every tool runs as the person chatting, so an
agency's agent sees only that agency's records. Tools that change something ask first.
"""

from typing import Annotated, Literal

import frappe
from frappe import _
from frappe.flow import Agent, ToolContext, tool
from frappe.utils import add_days, flt, getdate, nowdate

from pranele_travel.packages import fill_quote, fill_trip
from pranele_travel.pranele_travel.doctype.rate_contract.rate_contract import find_rate
from pranele_travel.price_requests import get_comparison, send_request

SERVICE_TYPES = Literal[
	"Room",
	"Extra bed",
	"Child",
	"Taxi per km",
	"Taxi per day",
	"Guide per day",
	"Activity per person",
	"Meal per person",
	"Other",
]

INSTRUCTIONS = """You are the Pranele travel assistant for a travel agency in India. You work in the
agency's travel CRM through tools, as the person you are helping, so you see only their agency's records.

The agency's work, in order:
- A trip request (CRM Deal) comes in from a client: destination, dates, adults, children.
- The agent asks suppliers (hotels, taxis, guides) for prices with a Price Request, or uses the prices in
  the suppliers' Rate Contracts, or starts from a ready-made Tour Package.
- A Travel Quote is built from lines (Budget / Standard / Premium options) with the agency's margin, and
  sent to the client by email or WhatsApp with a link where the client can accept it.
- When the trip request is Won, a Trip is made with a day-by-day itinerary. The trip takes its place,
  dates and party size from the agreed quote, not from the trip request: the request holds what the
  client first asked for, and the quote what was agreed. Different dates there are normal, not an error.

How to work:
- When the person says "this", "here" or "this trip", call read_screen to see what they have open.
- Start with trip_request_summary for anything about a trip request, and read before you change.
- Never invent prices: prices come from rate contracts, supplier offers or packages. If none fits, say so
  and offer to ask suppliers.
- Tools that change records ask the person to approve. Do only what was asked.
- Never show supplier costs or the agency's margin in text meant for the client.
- Reply in short, plain sentences. Link every record you mention, e.g.
  [QTN-2027-00001](/desk/travel-quote/QTN-2027-00001) or [the trip request](/crm/deals/CRM-DEAL-2026-00001).

You are helping {{ full_name }} ({{ user }}). Today is {{ frappe.utils.get_weekday() }}, {{ today }}."""


def get_doc(doctype: str, name: str, ptype: str = "read"):
	doc = frappe.get_doc(doctype, name)
	doc.check_permission(ptype)
	return doc


def quote_summary(quote) -> dict:
	options = quote.options_in_use()
	return {
		"quote": quote.name,
		"version": quote.version,
		"status": quote.status,
		"valid_till": str(quote.valid_till or ""),
		"destination": quote.destination,
		"travel_from": str(quote.travel_from or ""),
		"travel_to": str(quote.travel_to or ""),
		"adults": quote.adults,
		"children": quote.children,
		"options": {
			o: {
				"price": quote.get(f"{o.lower()}_sell"),
				"per_person": quote.get(f"{o.lower()}_per_person"),
				"cost": quote.get(f"{o.lower()}_cost"),
			}
			for o in options
		},
		"sent_status": quote.sent_status,
		"accepted_option": quote.get("accepted_option"),
		"client_link": getattr(quote, "client_link", None),
		"lines": len(quote.lines),
	}


@tool
def trip_request_summary(
	deal: Annotated[str, "The trip request (CRM Deal) name"], *, ctx: ToolContext
) -> dict:
	"""Everything about one trip request: the client's ask, its quotes and their versions, price
	requests with the offers received, and the trip once it is won."""
	doc = get_doc("CRM Deal", deal)
	quotes = frappe.get_list(
		"Travel Quote", filters={"deal": deal}, pluck="name", order_by="version asc, creation asc"
	)
	requests = frappe.get_list("Price Request", filters={"deal": deal}, pluck="name", order_by="creation asc")
	trip = frappe.get_list("Trip", filters={"deal": deal}, fields=["name", "status", "selling_price"])
	return {
		"deal": doc.name,
		"status": doc.status,
		"client": doc.get("lead_name") or doc.get("organization"),
		"destination": doc.get("destination"),
		"travel_from": str(doc.get("travel_from") or ""),
		"travel_to": str(doc.get("travel_to") or ""),
		"adults": doc.get("adults"),
		"children": doc.get("children"),
		"quotes": [quote_summary(frappe.get_doc("Travel Quote", q)) for q in quotes],
		"price_requests": [{"price_request": r, **get_comparison(r)} for r in requests],
		"trip": trip[0] if trip else None,
	}


@tool
def find_packages(
	search: Annotated[
		str | None, "Part of the package's name or destination, like Coorg; leave out to list them all"
	] = None,
	*,
	ctx: ToolContext,
) -> list[dict]:
	"""The agency's ready-made tour packages whose name or destination matches, active ones first.
	A package with active 0 is switched off; mention it rather than use it."""
	or_filters = None
	if search:
		like = ("like", f"%{search.strip()}%")
		or_filters = {"package_name": like, "destination": like, "name": like}
	return frappe.get_list(
		"Tour Package",
		or_filters=or_filters,
		fields=["name", "package_name", "destination", "active", "nights", "pricing", "price_per_person"],
		order_by="active desc, package_name asc",
		limit=50,
	)


@tool
def contract_rate(
	supplier: Annotated[str, "Travel Supplier name"],
	service_type: SERVICE_TYPES,
	date: Annotated[str, "The day the service is used, YYYY-MM-DD"],
	description: Annotated[str | None, "Room or service wording, like Deluxe room"] = None,
	*,
	ctx: ToolContext,
) -> dict:
	"""The contracted price a supplier gives this agency for a service on a date."""
	get_doc("Travel Supplier", supplier)
	return find_rate(supplier, service_type, date, description)


@tool
def offers_for_price_request(
	price_request: Annotated[str, "Price Request name"], *, ctx: ToolContext
) -> dict:
	"""The offers suppliers sent for a price request, cheapest first, and who has not replied."""
	return get_comparison(price_request)


@tool
def follow_ups(*, ctx: ToolContext) -> dict:
	"""What needs a follow-up today: the person's open tasks due by today, quotes sent three or more
	days ago without an answer, and price requests still waiting for supplier offers."""
	today = getdate(nowdate())
	tasks = frappe.get_list(
		"CRM Task",
		filters={"status": ("not in", ("Done", "Canceled")), "due_date": ("<=", f"{today} 23:59:59")},
		fields=["name", "title", "due_date", "reference_docname"],
		order_by="due_date asc",
		limit=50,
	)
	quotes = frappe.get_list(
		"Travel Quote",
		filters={"status": "Sent", "sent_on": ("<", add_days(today, -2))},
		fields=["name", "deal", "title", "sent_on"],
		order_by="sent_on asc",
		limit=50,
	)
	requests = frappe.get_list(
		"Price Request",
		filters={"status": "Waiting for offers"},
		fields=["name", "deal", "service_type", "reply_by"],
		order_by="reply_by asc",
		limit=50,
	)
	return {"tasks": tasks, "quotes_waiting_for_client": quotes, "price_requests_waiting": requests}


@tool
def client_message(
	quote: Annotated[str, "Travel Quote name"],
	channel: Literal["email", "whatsapp"] = "whatsapp",
	*,
	ctx: ToolContext,
) -> dict:
	"""The facts for a message to the client about a quote: prices per option, dates and the link
	where the client can see and accept it. Use these to write the message; costs are left out."""
	doc = get_doc("Travel Quote", quote)
	client = (
		frappe.db.get_value("Contact", doc.client, ["full_name", "consent_messages"], as_dict=True)
		if doc.client
		else None
	)
	agency = frappe.db.get_value("Travel Agency", doc.agency, "agency_name") if doc.agency else ""
	return {
		"channel": channel,
		"client_name": client.full_name if client else None,
		"client_agrees_to_messages": bool(client and client.consent_messages),
		"agency_name": agency,
		"destination": doc.destination,
		"travel_from": str(doc.travel_from or ""),
		"travel_to": str(doc.travel_to or ""),
		"options": {
			o: {"price": doc.get(f"{o.lower()}_sell"), "per_person": doc.get(f"{o.lower()}_per_person")}
			for o in doc.options_in_use()
		},
		"valid_till": str(doc.valid_till or ""),
		"client_link": getattr(doc, "client_link", None),
		"note": "Use the Send button on the quote to email the PDF or open WhatsApp.",
	}


@tool(requires_confirmation=True)
def create_quote(
	deal: Annotated[str, "The trip request (CRM Deal) name"],
	package: Annotated[str | None, "A Tour Package to start from"] = None,
	margin_percent: Annotated[float | None, "The agency's margin; leave out for the usual 10%"] = None,
	*,
	ctx: ToolContext,
) -> dict:
	"""Make a new draft quote for a trip request, with the client, dates and party size taken from
	the request, optionally filled from a tour package. Lines without a contract rate are listed in
	to_price for the agent to price by hand."""
	get_doc("CRM Deal", deal)
	values = {"doctype": "Travel Quote", "deal": deal}
	if margin_percent is not None:
		values["margin_percent"] = flt(margin_percent)
	doc = frappe.get_doc(values).insert()
	to_price = []
	if package:
		to_price = fill_quote(doc.name, package)["to_price"]
		doc.reload()
	return {**quote_summary(doc), "to_price": to_price}


@tool(requires_confirmation=True)
def ask_suppliers(
	deal: Annotated[str, "The trip request (CRM Deal) name"],
	service_type: SERVICE_TYPES,
	details: Annotated[str, "What is needed, as the supplier should read it, like 2 Deluxe rooms, breakfast"],
	suppliers: Annotated[list[str], "Travel Supplier names to ask"],
	*,
	ctx: ToolContext,
) -> dict:
	"""Ask suppliers for their price for a trip request: makes a Price Request and sends each supplier
	a private reply link by email, or gives a WhatsApp link for suppliers without email."""
	deal_doc = get_doc("CRM Deal", deal)
	if not deal_doc.get("travel_from"):
		frappe.throw(_("The trip request needs a travel date first"))
	doc = frappe.get_doc(
		{
			"doctype": "Price Request",
			"deal": deal,
			"service_type": service_type,
			"details": details,
			"destination": deal_doc.get("destination"),
			"date_from": deal_doc.get("travel_from"),
			"date_to": deal_doc.get("travel_to"),
			"adults": deal_doc.get("adults"),
			"children": deal_doc.get("children"),
			"suppliers": [{"supplier": s} for s in suppliers],
		}
	).insert()
	return {"price_request": doc.name, "sent": send_request(doc.name)}


@tool(requires_confirmation=True)
def plan_trip_from_package(
	trip: Annotated[str, "Trip name"],
	package: Annotated[str, "Tour Package name"],
	*,
	ctx: ToolContext,
) -> dict:
	"""Replace a trip's day-by-day plan with a package's days, dated from the trip's start. The
	package itself is not changed."""
	fill_trip(trip, package)
	doc = frappe.get_doc("Trip", trip)
	return {
		"trip": doc.name,
		"days": [{"date": str(d.day_date or ""), "title": d.title} for d in doc.itinerary],
	}


TOOLS = [
	trip_request_summary,
	find_packages,
	contract_rate,
	offers_for_price_request,
	follow_ups,
	client_message,
	create_quote,
	ask_suppliers,
	plan_trip_from_package,
]


AGENT_NAME = "pranele_travel/Pranele Travel"


def sync_on_first_model(doc, method=None):
	"""Flow Model on_update: make the travel agent when the site's first model is switched on,
	instead of waiting for the next migrate."""
	if doc.enabled and not frappe.db.exists("Flow Agent", AGENT_NAME):
		for agent in get_agents():
			agent.sync()


def get_agents() -> list[Agent]:
	"""flow_agents hook: the Pranele Travel agent, once the site has a Flow model to run it."""
	from frappe.flow.tools.builtins import load_skill, read_records, read_screen

	model = frappe.db.get_value("Flow Model", {"enabled": 1}, "name")
	if not model:
		return []
	return [
		Agent(
			name="Pranele Travel",
			description=_("Quotes, supplier prices, packages and trips for your agency"),
			model=model,
			instructions=INSTRUCTIONS,
			tools=[*TOOLS, read_screen, read_records, load_skill],
			skills=["travel-crm"],
		)
	]
