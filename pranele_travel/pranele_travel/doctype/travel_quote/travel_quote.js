// Copyright (c) 2026, Navaneeth B and contributors
// For license information, please see license.txt

const QUOTE_OPTIONS = ["Budget", "Standard", "Premium"];

frappe.ui.form.on("Travel Quote", {
	refresh(frm) {
		show_summary(frm);
		frm.set_query("supplier_offer", "lines", () => ({
			filters: { status: ["!=", "Not chosen"] },
		}));
		if (!frm.is_new()) add_version_buttons(frm);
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
		frappe.model.set_value(cdt, cdn, { supplier_offer: null, rate_contract: null, unit_cost: 0 });
	},
	qty: show_summary,
	unit_cost: show_summary,
	margin_percent: show_summary,
	own_margin: show_summary,
	option: show_summary,
	lines_remove: show_summary,
});

// The same sums the server makes on save, so the agent sees them while typing.
function show_summary(frm) {
	const people = (frm.doc.adults || 0) + (frm.doc.children || 0);
	const lines = frm.doc.lines || [];
	const named = QUOTE_OPTIONS.filter((o) => lines.some((l) => l.option === o));
	const options = named.length ? named : ["Standard"];
	const sell = (l) => {
		const cost = flt(l.qty) * flt(l.unit_cost);
		return [
			cost,
			cost * (1 + (l.own_margin ? flt(l.margin_percent) : flt(frm.doc.margin_percent)) / 100),
		];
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

const QUOTE_METHOD = "pranele_travel.pranele_travel.doctype.travel_quote.travel_quote.";

function add_version_buttons(frm) {
	if (frm.doc.status === "Replaced") {
		frm.set_read_only();
		frm.dashboard.set_headline(
			__("Version {0} was replaced by {1}.", [
				frm.doc.version,
				`<a href="/desk/travel-quote/${encodeURIComponent(frm.doc.replaced_by)}">${frappe.utils.escape_html(
					frm.doc.replaced_by,
				)}</a>`,
			]),
		);
	} else {
		frm.add_custom_button(__("Save as new version"), () => {
			const go = () =>
				frappe.call({
					method: QUOTE_METHOD + "new_version",
					args: { quote: frm.doc.name },
					freeze: true,
					callback: (r) => frappe.set_route("Form", "Travel Quote", r.message),
				});
			frm.is_dirty() ? frm.save().then(go) : go();
		});
		const mark = (status) =>
			frappe.call({
				method: QUOTE_METHOD + "set_status",
				args: { quote: frm.doc.name, status },
				callback: () => frm.reload_doc(),
			});
		if (frm.doc.status === "Draft")
			frm.add_custom_button(__("Mark as sent"), () => mark("Sent"), __("Status"));
		if (["Draft", "Sent"].includes(frm.doc.status))
			frm.add_custom_button(__("Mark as accepted"), () => mark("Accepted"), __("Status"));
	}
	if (frm.doc.version > 1 || frm.doc.replaced_by) show_versions(frm);
}

function show_versions(frm) {
	frappe.call({
		method: QUOTE_METHOD + "get_versions",
		args: { quote: frm.doc.name },
		callback(r) {
			const rows = (r.message || [])
				.map((v) => {
					const label = `${__("Version {0}", [v.version])}: ${__(v.status)}, ${format_currency(v.standard_sell)}`;
					return v.name === frm.doc.name
						? `<b>${label}</b>`
						: `<a href="/desk/travel-quote/${encodeURIComponent(v.name)}">${label}</a>`;
				})
				.join(" · ");
			frm.dashboard.add_comment(`${__("Versions")}: ${rows}`, "blue", true);
		},
	});
}
