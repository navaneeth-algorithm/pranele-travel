"""Pricing help on the quote's page inside Pranele CRM (/crm/quotes/<name>).

The same help the desk form gives while the agent types: a line priced from a rate contract
fills its cost as soon as the supplier and service are picked, a supplier offer brings its
price, per-traveller lines follow the head count, and a summary table shows cost, margin,
selling price and price per person for each option. Versions of the quote are listed under it.
The server works all of this out again on save. It is a CRM page controller (classes
`TravelQuote` and `QuoteLine` in a CRM Form Script).
"""

import frappe

PRICING_SCRIPT = "Pranele: quote pricing"
PRICING_JS = """const PRANELE_OPTIONS = ["Budget", "Standard", "Premium"]
const PRANELE_QUOTE = "pranele_travel.pranele_travel.doctype.travel_quote.travel_quote."

// in the site's currency, as the CRM shows its own currency fields
function praneleMoney(value) {
	const currency = window.sysdefaults?.currency || "INR"
	try {
		return new Intl.NumberFormat(undefined, { style: "currency", currency, maximumFractionDigits: 2 }).format(value || 0)
	} catch (e) {
		return currency + " " + Number(value || 0).toFixed(2)
	}
}

function praneleEscape(text) {
	return String(text ?? "").replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";")
}

// The same sums the server makes on save, so the agent sees them while typing.
function praneleSummary(ctx) {
	const doc = ctx.doc
	const people = (doc.adults || 0) + (doc.children || 0)
	const lines = doc.lines || []
	const inAll = lines.some((l) => !l.option || l.option === "All")
	const options = PRANELE_OPTIONS.filter(
		(o) => lines.some((l) => l.option === o) || (o === "Standard" && (inAll || !lines.length)),
	)
	// each line's own cost and selling price follow too
	lines.forEach((l) => {
		const cost = Number(l.qty || 0) * Number(l.unit_cost || 0)
		const margin = l.own_margin ? Number(l.margin_percent || 0) : Number(doc.margin_percent || 0)
		const sell = Math.round(cost * (1 + margin / 100) * 100) / 100
		if (Math.abs((l.cost || 0) - cost) > 0.005) l.cost = cost
		if (Math.abs((l.sell_price || 0) - sell) > 0.005) l.sell_price = sell
	})
	const cells = options.map((option) => {
		let cost = 0
		let price = 0
		lines
			.filter((l) => !l.option || l.option === "All" || l.option === option)
			.forEach((l) => {
				const c = Number(l.qty || 0) * Number(l.unit_cost || 0)
				const margin = l.own_margin ? Number(l.margin_percent || 0) : Number(doc.margin_percent || 0)
				cost += c
				price += c * (1 + margin / 100)
			})
		return { option, cost, price, margin: price - cost, per_person: people ? price / people : 0 }
	})
	const row = (label, key, bold) =>
		'<tr class="border-t"><td class="py-1.5 pr-4 text-ink-gray-6">' + label + "</td>" +
		cells
			.map((c) => '<td class="py-1.5 pl-4 text-right' + (bold ? " font-semibold" : "") + '">' + praneleMoney(c[key]) + "</td>")
			.join("") +
		"</tr>"
	let html =
		'<div class="text-base"><div class="mb-2 font-semibold text-ink-gray-8">' + __("Summary") + "</div>" +
		'<table class="w-full max-w-xl"><thead><tr><th></th>' +
		cells.map((c) => '<th class="pb-1.5 pl-4 text-right font-medium text-ink-gray-6">' + __(c.option) + "</th>").join("") +
		"</tr></thead><tbody>" +
		row(__("Cost"), "cost") +
		row(__("Margin"), "margin") +
		row(__("Selling price"), "price", true) +
		row(__("Per person ({0})", [people]), "per_person", true) +
		"</tbody></table>"
	if (praneleVersions(ctx).length > 1) {
		html +=
			'<div class="mt-3 text-ink-gray-7">' + __("Versions") + ": " +
			praneleVersions(ctx)
				.map((v) => {
					const label = praneleEscape(__("Version {0}", [v.version]) + ": " + __(v.status) + ", " + praneleMoney(v.standard_sell))
					return v.name === doc.name
						? "<b>" + label + "</b>"
						: '<a class="underline" href="/crm/quotes/' + encodeURIComponent(v.name) + '">' + label + "</a>"
				})
				.join(" \\u00b7 ") +
			"</div>"
	}
	ctx.setFieldHtml("summary_html", html + "</div>")
}

// kept on the page's document, so a line's change still shows them
function praneleVersions(ctx) {
	return ctx._originalDocumentContext?.praneleVersions || []
}

// Per-traveller lines follow the head count, as the server does on save.
function praneleCountTravellers(ctx) {
	const doc = ctx.doc
	const people = (doc.adults || 0) + (doc.children || 0) || 1
	;(doc.lines || [])
		.filter((l) => l.per_traveller)
		.forEach((l) => {
			l.qty = Number(l.qty_per_traveller || 1) * people
		})
	praneleSummary(ctx)
}

class TravelQuote {
	async onLoad() {
		// the summary table shows these totals, so the page leaves out their read-only copies
		for (const option of ["budget", "standard", "premium"]) {
			this.setFieldProperty("section_" + option, "hidden", 1)
			for (const total of ["cost", "sell", "margin", "per_person"]) {
				this.setFieldProperty(option + "_" + total, "hidden", 1)
			}
			this.setFieldProperty("column_break_" + option, "hidden", 1)
		}
		praneleSummary(this)
		if (this.doc.__islocal || !this.doc.name) return
		if ((this.doc.version || 1) > 1 || this.doc.replaced_by) {
			this._originalDocumentContext.praneleVersions = await call(PRANELE_QUOTE + "get_versions", { quote: this.doc.name })
			praneleSummary(this)
		}
	}
	adults() {
		praneleCountTravellers(this)
	}
	children() {
		praneleCountTravellers(this)
	}
	margin_percent() {
		praneleSummary(this)
	}
	lines_remove() {
		praneleSummary(this)
	}
}

class QuoteLine {
	line() {
		return (this.doc.lines || []).find((r) => r.idx === this.currentRowIdx)
	}
	refresh() {
		praneleSummary(this)
	}
	// Show the contract rate as soon as the supplier is picked; the server checks it again on save.
	async contractRate() {
		const line = this.line()
		if (!line || line.price_source !== "Rate contract" || !line.supplier || !line.service_type) {
			return praneleSummary(this)
		}
		const date = line.service_date || this.doc.travel_from
		if (!date) {
			toast.warning(__("Give the line a date to look up the contract rate"))
			return
		}
		const lookup = (description) =>
			call("pranele_travel.pranele_travel.doctype.rate_contract.rate_contract.find_rate", {
				supplier: line.supplier,
				service_type: line.service_type,
				date,
				description: description || null,
			})
		let rate = await lookup(line.description)
		if (!rate.found && rate.reason === "no_rate" && line.description) rate = await lookup(null)
		if (rate.found) {
			line.unit_cost = rate.rate
			line.rate_contract = rate.rate_contract
		} else {
			line.unit_cost = 0
			line.rate_contract = null
			toast.warning(rate.message)
		}
		praneleSummary(this)
	}
	async supplier_offer() {
		const line = this.line()
		if (!line?.supplier_offer) return
		const offer = await call("frappe.client.get_value", {
			doctype: "Supplier Offer",
			filters: line.supplier_offer,
			fieldname: ["supplier", "price"],
		})
		line.supplier = offer.supplier
		line.unit_cost = offer.price
		praneleSummary(this)
	}
	price_source() {
		const line = this.line()
		if (!line) return
		line.supplier_offer = null
		line.rate_contract = null
		line.unit_cost = 0
		return this.contractRate()
	}
	supplier() {
		return this.contractRate()
	}
	service_type() {
		return this.contractRate()
	}
	service_date() {
		return this.contractRate()
	}
	description() {
		return this.contractRate()
	}
	per_traveller() {
		praneleCountTravellers(this)
	}
	qty_per_traveller() {
		praneleCountTravellers(this)
	}
	qty() {
		this.refresh()
	}
	unit_cost() {
		this.refresh()
	}
	margin_percent() {
		this.refresh()
	}
	own_margin() {
		this.refresh()
	}
	option() {
		this.refresh()
	}
	lines_add() {
		this.refresh()
	}
}
"""


def setup_quote_pricing():
	"""Put the pricing help on the quote's page in Pranele CRM; kept up to date on every migrate."""
	if frappe.db.exists("CRM Form Script", PRICING_SCRIPT):
		frappe.db.set_value("CRM Form Script", PRICING_SCRIPT, {"script": PRICING_JS, "enabled": 1})
		return
	frappe.get_doc(
		doctype="CRM Form Script",
		name=PRICING_SCRIPT,
		dt="Travel Quote",
		view="Form",
		enabled=1,
		script=PRICING_JS,
	).insert(ignore_permissions=True)
