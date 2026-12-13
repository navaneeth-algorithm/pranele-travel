// Copyright (c) 2026, Navaneeth B and contributors
// For license information, please see license.txt

const QUOTE_OPTIONS = ["Budget", "Standard", "Premium"];

frappe.ui.form.on("Travel Quote", {
	refresh(frm) {
		show_summary(frm);
		frm.set_query("supplier_offer", "lines", () => ({
			filters: { status: ["!=", "Not chosen"] },
		}));
		if (!frm.is_new() && frm.doc.deal) {
			frm.add_custom_button(__("Open trip request"), () =>
				window.open("/crm/deals/" + encodeURIComponent(frm.doc.deal), "_blank"),
			);
		}
	},
	adults: show_summary,
	children: show_summary,
	margin_percent: show_summary,
});

frappe.ui.form.on("Quote Line", {
	supplier_offer(frm, cdt, cdn) {
		const line = locals[cdt][cdn];
		if (!line.supplier_offer) return;
		frappe.db
			.get_value("Supplier Offer", line.supplier_offer, ["supplier", "price"])
			.then(({ message }) => {
				frappe.model.set_value(cdt, cdn, { supplier: message.supplier, unit_cost: message.price });
			});
	},
	price_source(frm, cdt, cdn) {
		frappe.model
			.set_value(cdt, cdn, { supplier_offer: null, rate_contract: null, unit_cost: 0 })
			.then(() => fill_contract_rate(frm, cdt, cdn));
	},
	supplier: fill_contract_rate,
	service_type: fill_contract_rate,
	service_date: fill_contract_rate,
	description: fill_contract_rate,
	qty: show_summary,
	unit_cost: show_summary,
	margin_percent: show_summary,
	option: show_summary,
	lines_remove: show_summary,
});

// Show the contract rate as soon as the supplier is picked; the server checks it again on save.
function fill_contract_rate(frm, cdt, cdn) {
	const line = locals[cdt][cdn];
	if (line.price_source !== "Rate contract" || !line.supplier || !line.service_type) return;
	const date = line.service_date || frm.doc.travel_from;
	if (!date) {
		frappe.show_alert({
			message: __("Give the line a date to look up the contract rate"),
			indicator: "orange",
		});
		return;
	}
	const lookup = (description) =>
		frappe.xcall("pranele_travel.pranele_travel.doctype.rate_contract.rate_contract.find_rate", {
			supplier: line.supplier,
			service_type: line.service_type,
			date,
			description: description || null,
		});
	lookup(line.description)
		.then((rate) => (!rate.found && rate.reason === "no_rate" && line.description ? lookup(null) : rate))
		.then((rate) => {
			if (rate.found) {
				frappe.model.set_value(cdt, cdn, { unit_cost: rate.rate, rate_contract: rate.rate_contract });
			} else {
				frappe.model.set_value(cdt, cdn, { unit_cost: 0, rate_contract: null });
				frappe.show_alert({ message: rate.message, indicator: "orange" }, 7);
			}
		});
}

// The same sums the server makes on save, so the agent sees them while typing.
function show_summary(frm) {
	const people = (frm.doc.adults || 0) + (frm.doc.children || 0);
	const lines = frm.doc.lines || [];
	const named = QUOTE_OPTIONS.filter((o) => lines.some((l) => l.option === o));
	const options = named.length ? named : ["Standard"];
	const sell = (l) => {
		const cost = flt(l.qty) * flt(l.unit_cost);
		return [cost, cost * (1 + (flt(l.margin_percent) || flt(frm.doc.margin_percent)) / 100)];
	};
	const cells = options.map((option) => {
		let cost = 0;
		let price = 0;
		lines
			.filter((l) => !l.option || l.option === "All" || l.option === option)
			.forEach((l) => {
				const [c, s] = sell(l);
				cost += c;
				price += s;
			});
		return { option, cost, price, margin: price - cost, per_person: people ? price / people : 0 };
	});
	const row = (label, key, bold) =>
		`<tr><td>${label}</td>${cells
			.map(
				(c) =>
					`<td class="text-right">${bold ? "<b>" : ""}${format_currency(c[key])}${bold ? "</b>" : ""}</td>`,
			)
			.join("")}</tr>`;
	frm.get_field("summary_html").$wrapper.html(`
		<table class="table table-bordered" style="max-width: 640px">
			<thead><tr><th></th>${cells.map((c) => `<th class="text-right">${__(c.option)}</th>`).join("")}</tr></thead>
			<tbody>
				${row(__("Cost"), "cost")}
				${row(__("Margin"), "margin")}
				${row(__("Selling price"), "price", true)}
				${row(__("Per person ({0})", [people]), "per_person", true)}
			</tbody>
		</table>`);
}
